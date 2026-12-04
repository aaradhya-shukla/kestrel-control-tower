"""Load and validate registry.yaml. No compiler: metadata plus one SQL template per metric."""

from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

import yaml

METRICS_DIR = Path(__file__).parent
UNITS = ("percent", "per_100")


@dataclass(frozen=True)
class Dimension:
    """A breakdown. `column` is an expression over the template's columns; `labels` maps keys to
    display names; `filter_by` lists the lookup columns a filter value may match."""

    column: str
    labels: str | None = None
    filter_table: str | None = None
    filter_by: tuple[str, ...] = ()
    time: bool = False


_FISCAL_QUARTER = (
    "printf('Q%d FY%02d', (month(period_date) + 8) % 12 // 3 + 1, "
    "(year(period_date) + CASE WHEN month(period_date) >= 4 THEN 1 ELSE 0 END) % 100)"
)

DIMENSIONS: dict[str, Dimension] = {
    "region": Dimension(
        "region_id",
        "SELECT region_id AS key, region_name AS label FROM clean.regions",
        "clean.regions",
        ("region_id", "region_code", "region_name"),
    ),
    "warehouse": Dimension(
        "warehouse_id",
        "SELECT warehouse_id AS key, warehouse_code || ' ' || warehouse_name AS label "
        "FROM clean.warehouses",
        "clean.warehouses",
        ("warehouse_id", "warehouse_code"),
    ),
    "route": Dimension(
        "route_id",
        "SELECT route_id AS key, route_code AS label FROM clean.routes",
        "clean.routes",
        ("route_id", "route_code"),
    ),
    "outlet": Dimension(
        "outlet_id",
        "SELECT outlet_id AS key, outlet_code || ' ' || outlet_name AS label FROM clean.outlets",
        "clean.outlets",
        ("outlet_id", "outlet_code"),
    ),
    "channel": Dimension("channel", filter_table="clean.orders", filter_by=("channel",)),
    "category": Dimension("category", filter_table="clean.products", filter_by=("category",)),
    "order_status": Dimension("order_status"),
    "week": Dimension("CAST(date_trunc('week', period_date) AS DATE)", time=True),
    "month": Dimension("strftime(period_date, '%Y-%m')", time=True),
    "quarter": Dimension(_FISCAL_QUARTER, time=True),
}

FILTERABLE = ("region", "warehouse", "route", "outlet", "channel", "category")


@dataclass(frozen=True)
class Param:
    type: type
    default: float
    min: float
    max: float


@dataclass(frozen=True)
class Metric:
    name: str
    label: str
    description: str
    unit: str
    precision: int
    date_basis: str
    grain: str
    count_noun: str
    breakdowns: tuple[str, ...]
    owner: str
    sql: str
    params: dict[str, Param] = field(default_factory=dict)
    sensitivity: dict | None = None
    headline: bool = False
    caveat: dict | None = None  # {text, findings}: marks the metric as indicative

    @property
    def filters(self) -> tuple[str, ...]:
        return tuple(d for d in FILTERABLE if d in self.breakdowns)


def _caveat(name: str, spec: dict | None) -> dict | None:
    if spec is None:
        return None
    if not spec.get("text") or not spec.get("findings"):
        raise ValueError(f"registry: {name} caveat needs text and findings")
    return {"text": " ".join(spec["text"].split()), "findings": list(spec["findings"])}


def _metric(name: str, spec: dict) -> Metric:
    sql_path = METRICS_DIR / "sql" / f"{name}.sql"
    if not sql_path.is_file():
        raise ValueError(f"registry: {name} has no template at {sql_path}")
    if spec["unit"] not in UNITS:
        raise ValueError(f"registry: {name} has unknown unit {spec['unit']!r}")
    unknown = set(spec["breakdowns"]) - DIMENSIONS.keys()
    if unknown:
        raise ValueError(f"registry: {name} has unknown breakdowns {sorted(unknown)}")
    params = _params(spec)
    sensitivity = spec.get("sensitivity")
    if sensitivity and sensitivity["param"] not in params:
        raise ValueError(f"registry: {name} sensitivity on undeclared param")
    sql = sql_path.read_text().strip().rstrip(";")
    for p in params:
        if f"${p}" not in sql:
            raise ValueError(f"registry: {name} declares {p} but its template never uses it")
    return Metric(
        name=name,
        label=spec["label"],
        description=" ".join(spec["description"].split()),
        unit=spec["unit"],
        precision=spec["precision"],
        date_basis=spec["date_basis"],
        grain=spec["grain"],
        count_noun=spec["count_noun"],
        breakdowns=tuple(spec["breakdowns"]),
        owner=spec["owner"],
        sql=sql,
        params=params,
        sensitivity=sensitivity,
        headline=spec.get("headline", False),
        caveat=_caveat(name, spec.get("caveat")),
    )


def _params(spec: dict) -> dict[str, Param]:
    return {
        p: Param({"int": int, "float": float}[v["type"]], v["default"], v["min"], v["max"])
        for p, v in (spec.get("params") or {}).items()
    }


@dataclass(frozen=True)
class RankingRule:
    """The one rule every worst-first ranking follows (D-07)."""

    min_orders: int
    min_qualifying: int
    note: str


# Every ranking takes these; min_orders defaults to the shared rule.
RANKING_PARAMS = {"n": Param(int, 5, 1, 50)}


KINDS = ("ranking", "breakdown", "sql")


@dataclass(frozen=True)
class Analysis:
    """A governed analysis (D-23), one of three kinds:
    - ranking: `metric` by `by`, worst first, under the shared ranking rule;
    - breakdown: `metric` by `by` (e.g. OTIF by region), with the metric's own caveat;
    - sql: its own template, run by a named runner in analysis_service.
    `sql`, when set on a ranking, computes the per-entity rows itself (e.g. closed outlets)."""

    name: str
    kind: str
    label: str
    description: str
    owner: str
    params: dict[str, Param]
    default_period: str
    metric: str | None = None
    by: str | None = None
    entity: str | None = None
    sql: str | None = None
    caveat: dict | None = None


def _analysis(name: str, spec: dict, rule: RankingRule, metrics: dict[str, Metric]) -> Analysis:
    kind = spec.get("kind", "ranking")
    if kind not in KINDS:
        raise ValueError(f"registry: analysis {name} has unknown kind {kind!r}")
    metric_name = spec.get("metric")
    if kind in ("ranking", "breakdown"):
        metric = metrics.get(metric_name)
        if metric is None:
            raise ValueError(f"registry: analysis {name} uses unknown metric {metric_name!r}")
        if spec["by"] not in metric.breakdowns:
            raise ValueError(
                f"registry: analysis {name}: {metric.name} has no {spec['by']} breakdown"
            )
    sql = None
    if spec.get("sql"):
        sql_path = METRICS_DIR / "sql" / spec["sql"]
        if not sql_path.is_file():
            raise ValueError(f"registry: analysis {name} has no template at {sql_path}")
        sql = sql_path.read_text().strip().rstrip(";")
        # a template must apply the period and the server-injected scope
        for p in ("start", "end", "scope_region_id"):
            if f"${p}" not in sql:
                raise ValueError(f"registry: analysis {name} template never uses ${p}")
    elif kind == "sql":
        raise ValueError(f"registry: analysis {name} is kind sql but has no template")
    params = _params(spec)
    if kind == "ranking":
        params = {**RANKING_PARAMS, "min_orders": Param(int, rule.min_orders, 1, 1000), **params}
    return Analysis(
        name=name,
        kind=kind,
        label=spec["label"],
        description=" ".join(spec["description"].split()),
        owner=spec["owner"],
        params=params,
        default_period=spec.get("default_period", "last_month"),
        metric=metric_name,
        by=spec.get("by"),
        entity=spec.get("entity"),
        sql=sql,
        caveat=_caveat(name, spec.get("caveat")),
    )


def _load() -> dict:
    return yaml.safe_load((METRICS_DIR / "registry.yaml").read_text())


@cache
def load_registry() -> dict[str, Metric]:
    return {name: _metric(name, m) for name, m in _load()["metrics"].items()}


@cache
def load_ranking_rule() -> RankingRule:
    r = _load()["ranking"]
    return RankingRule(r["min_orders"], r["min_qualifying"], " ".join(r["note"].split()))


@cache
def load_analyses() -> dict[str, Analysis]:
    rule, metrics = load_ranking_rule(), load_registry()
    return {
        name: _analysis(name, a, rule, metrics)
        for name, a in (_load().get("analyses") or {}).items()
    }
