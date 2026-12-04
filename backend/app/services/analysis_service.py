"""Governed rankings (D-07, D-23): outlets, warehouses and routes by case fill, worst first,
under one shared rule. Scope and period are injected exactly as for the metrics."""

import duckdb

from app.auth.scope import NATIONAL, Scope
from app.core.db import read_dates
from app.core.errors import InvalidRequest
from app.core.periods import resolve_period
from app.metrics.registry import Analysis, load_analyses, load_ranking_rule
from app.services.metric_service import bind_params, built_at, compute_metric, format_value


def get_analysis(name: str) -> Analysis:
    analyses = load_analyses()
    if name not in analyses:
        raise InvalidRequest(f"unknown analysis {name!r}; known analyses: {', '.join(analyses)}")
    return analyses[name]


def _rows_from_sql(con, analysis: Analysis, scope: Scope, start, end) -> tuple[list[dict], int]:
    cur = con.execute(
        analysis.sql, {"start": start, "end": end, "scope_region_id": scope.region_id}
    )
    names = [d[0] for d in cur.description]
    rows = [dict(zip(names, r, strict=True)) for r in cur.fetchall()]
    kept = [r for r in rows if not r.pop("closed_or_deleted")]
    for r in kept:
        r["label"] = f"{r['outlet_code']} {r['outlet_name']}"
    return kept, len(rows) - len(kept)


def _rows_from_metric(con, analysis: Analysis, scope: Scope, period: str) -> list[dict]:
    result = compute_metric(con, analysis.metric, scope=scope, period=period, breakdown=analysis.by)
    return [
        {
            "key": r.key,
            "label": r.label,
            "orders": r.count,
            "cases_short": None if r.denominator is None else r.denominator - r.numerator,
            "value": r.value,
        }
        for r in result.rows
    ]


def _count(n: int, entity: str) -> str:
    return f"{n} {entity[:-1] if n == 1 else entity}"


def run_ranking(
    con: duckdb.DuckDBPyConnection,
    name: str,
    *,
    scope: Scope = NATIONAL,
    period: str = "last_month",
    params: dict | None = None,
) -> dict:
    analysis = get_analysis(name)
    rule = load_ranking_rule()
    bound = bind_params(analysis.name, analysis.params, params)
    dates = read_dates(con)
    p = resolve_period(period, dates)
    metric_total = compute_metric(con, analysis.metric, scope=scope, period=period)

    excluded = {}
    if analysis.sql:
        rows, closed = _rows_from_sql(con, analysis, scope, p.start, p.end)
        excluded = {"closed_or_deleted": closed}
    else:
        rows = _rows_from_metric(con, analysis, scope, period)

    min_orders = bound["min_orders"]
    qualifying = sorted(
        (r for r in rows if r["orders"] >= min_orders and r["value"] is not None),
        key=lambda r: (r["value"], -(r["cases_short"] or 0), str(r["label"])),
    )
    entity = analysis.entity
    view = "national" if scope.region_id is None else scope.label
    if not qualifying:
        message = (
            f"No {entity[:-1]} in the {view} view has {min_orders}+ orders in this period "
            f"({p.range_label}), so there is nothing to rank."
        )
    elif len(qualifying) < rule.min_qualifying:
        message = (
            f"Only {_count(len(qualifying), entity)} {'has' if len(qualifying) == 1 else 'have'} "
            f"{min_orders}+ orders in this period ({p.range_label}): choose a longer period for a "
            "meaningful ranking."
        )
    else:
        message = None

    metric = metric_total.metric
    shown = [
        {
            **r,
            "rank": i,
            "formatted": format_value(metric, r["value"]),
        }
        for i, r in enumerate(qualifying[: bound["n"]], start=1)
    ]
    return {
        "analysis": analysis.name,
        "label": analysis.label,
        "entity": entity,
        "definition": analysis.description,
        "note": rule.note,
        "scope": scope.to_dict(),
        "period": p.to_dict(),
        "params": bound,
        "rows": shown,
        "qualifying": len(qualifying),
        "considered": len(rows),
        "ranked_among": (
            f"Ranked among {len(qualifying)} of {_count(len(rows), entity)} "
            f"with {min_orders}+ orders in this period"
        ),
        "excluded": excluded,
        "message": message,
        "view_average": {
            "label": f"{scope.label} average",
            "value": metric_total.total.value,
            "formatted": metric_total.total.formatted,
            "orders": metric_total.total.count,
        },
        "as_of": dates.as_of.isoformat(),
        "data_built_at": built_at(con),
    }
