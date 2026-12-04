"""Compute governed metrics: period, scope, filters and one breakdown over a registry template.

Every query is built from whitelisted pieces (template, dimension expressions); every value
from the caller is a bound parameter.
"""

from dataclasses import dataclass
from datetime import date

import duckdb

from app.auth.scope import NATIONAL, Scope, enforce, find_region
from app.core.db import read_dates
from app.core.errors import InvalidRequest
from app.core.periods import DataDates, Period, resolve_period
from app.metrics.registry import DIMENSIONS, Metric, load_registry


@dataclass(frozen=True)
class Row:
    key: object
    label: str
    value: float | None
    formatted: str
    numerator: float | None
    denominator: float | None
    count: int

    def to_dict(self) -> dict:
        key = self.key.isoformat() if isinstance(self.key, date) else self.key
        return {**self.__dict__, "key": key}


@dataclass(frozen=True)
class MetricResult:
    metric: Metric
    scope: Scope
    period: Period
    params: dict
    filters: dict
    breakdown: str | None
    total: Row
    rows: list[Row]
    data_built_at: str | None
    dates: DataDates

    def to_dict(self) -> dict:
        m = self.metric
        return {
            "metric": m.name,
            "label": m.label,
            "definition": m.description,
            "unit": m.unit,
            "count_noun": m.count_noun,
            "date_basis": m.date_basis,
            "indicative": m.caveat is not None,
            "caveat": m.caveat,
            "scope": self.scope.to_dict(),
            "period": self.period.to_dict(),
            "params": self.params,
            "filters": self.filters,
            "breakdown": self.breakdown,
            "total": self.total.to_dict(),
            "rows": [r.to_dict() for r in self.rows],
            "as_of": self.dates.as_of.isoformat(),
            "data_built_at": self.data_built_at,
        }


def get_metric(name: str) -> Metric:
    registry = load_registry()
    if name not in registry:
        raise InvalidRequest(f"unknown metric {name!r}; known metrics: {', '.join(registry)}")
    return registry[name]


def format_value(metric: Metric, value: float | None) -> str:
    if value is None:
        return "n/a"
    if metric.unit == "percent":
        return f"{value * 100:.{metric.precision}f}%"
    return f"{value:.{metric.precision}f}"


def bind_params(name: str, declared: dict, given: dict | None) -> dict:
    """Validate caller parameters against the registry's declared ones; fill defaults."""
    given = dict(given or {})
    unknown = set(given) - declared.keys()
    if unknown:
        raise InvalidRequest(f"{name} does not take {sorted(unknown)}")
    out = {}
    for param, p in declared.items():
        raw = given.get(param, p.default)
        try:
            value = p.type(raw)
        except (TypeError, ValueError):
            raise InvalidRequest(f"{param} must be a {p.type.__name__}, got {raw!r}") from None
        if not p.min <= value <= p.max:
            raise InvalidRequest(f"{param} must be between {p.min} and {p.max}, got {value}")
        out[param] = value
    return out


def _resolve_filters(con: duckdb.DuckDBPyConnection, metric: Metric, filters: dict | None) -> dict:
    resolved = {}
    for dim_name, value in (filters or {}).items():
        if dim_name not in metric.filters:
            raise InvalidRequest(
                f"{metric.name} cannot be filtered by {dim_name!r}; "
                f"allowed filters: {', '.join(metric.filters)}"
            )
        if dim_name == "region":
            resolved[dim_name] = find_region(con, value)[0]
            continue
        dim = DIMENSIONS[dim_name]
        match = " OR ".join(f"lower(CAST({c} AS VARCHAR)) = lower($v)" for c in dim.filter_by)
        row = con.execute(
            f"SELECT {dim.filter_by[0]} FROM {dim.filter_table} WHERE {match} LIMIT 1",
            {"v": str(value).strip()},
        ).fetchone()
        if row is None:
            raise InvalidRequest(f"unknown {dim_name} {value!r}")
        resolved[dim_name] = row[0]
    return resolved


def _row(metric: Metric, key, label, num, den, count) -> Row:
    value = None if not den else num / den * (100 if metric.unit == "per_100" else 1)
    return Row(key, label, value, format_value(metric, value), num, den, count or 0)


def built_at(con: duckdb.DuckDBPyConnection) -> str | None:
    row = con.execute("SELECT built_at FROM build_info").fetchone()
    return row[0].isoformat() if row else None


def compute_metric(
    con: duckdb.DuckDBPyConnection,
    name: str,
    *,
    scope: Scope = NATIONAL,
    period: str = "all_time",
    breakdown: str | None = None,
    filters: dict | None = None,
    params: dict | None = None,
) -> MetricResult:
    metric = get_metric(name)
    dates = read_dates(con)
    resolved_period = resolve_period(period, dates)
    bound = bind_params(metric.name, metric.params, params)
    if breakdown is not None and breakdown not in metric.breakdowns:
        raise InvalidRequest(
            f"{metric.name} cannot be broken down by {breakdown!r}; "
            f"allowed: {', '.join(metric.breakdowns)}"
        )
    resolved = _resolve_filters(con, metric, filters)
    enforce(con, scope, resolved)

    where = ["period_date BETWEEN $start AND $end"]
    args = {"start": resolved_period.start, "end": resolved_period.end, **bound}
    if scope.region_id is not None:
        where.append("region_id = $scope_region_id")
        args["scope_region_id"] = scope.region_id
    for dim_name, key in resolved.items():
        where.append(f"{DIMENSIONS[dim_name].column} = $f_{dim_name}")
        args[f"f_{dim_name}"] = key
    cte = f"WITH facts AS (\n{metric.sql}\n)"
    agg = "sum(num) AS num, sum(den) AS den, count(DISTINCT order_id) AS n"
    filtered = f"FROM facts WHERE {' AND '.join(where)}"

    num, den, n = con.execute(f"{cte} SELECT {agg} {filtered}", args).fetchone()
    total = _row(metric, None, "Total", num, den, n)

    rows = []
    if breakdown is not None:
        dim = DIMENSIONS[breakdown]
        labels = dim.labels or "SELECT NULL AS key, NULL AS label WHERE false"
        # time breakdowns sort chronologically (quarter labels do not sort as text)
        order = "agg.first_date" if dim.time else "agg.key"
        sql = (
            f"{cte}, agg AS (SELECT {dim.column} AS key, {agg}, min(period_date) AS first_date "
            f"{filtered} GROUP BY 1) "
            f"SELECT agg.key, coalesce(lbl.label, CAST(agg.key AS VARCHAR)), num, den, n "
            f"FROM agg LEFT JOIN ({labels}) lbl ON lbl.key = agg.key ORDER BY {order}"
        )
        rows = [_row(metric, *r) for r in con.execute(sql, args).fetchall()]

    return MetricResult(
        metric,
        scope,
        resolved_period,
        bound,
        resolved,
        breakdown,
        total,
        rows,
        built_at(con),
        dates,
    )


def compute_sensitivity(
    con: duckdb.DuckDBPyConnection,
    name: str,
    *,
    scope: Scope = NATIONAL,
    period: str = "all_time",
    filters: dict | None = None,
    params: dict | None = None,
) -> list[tuple[float, Row]]:
    """The metric at each value of its declared sensitivity parameter (OTIF: 0.80–0.95)."""
    metric = get_metric(name)
    if metric.sensitivity is None:
        raise InvalidRequest(f"{name} has no sensitivity table")
    param = metric.sensitivity["param"]
    return [
        (
            value,
            compute_metric(
                con,
                name,
                scope=scope,
                period=period,
                filters=filters,
                params={**(params or {}), param: value},
            ).total,
        )
        for value in metric.sensitivity["values"]
    ]
