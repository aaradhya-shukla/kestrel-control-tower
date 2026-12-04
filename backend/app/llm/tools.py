"""LLM tools generated from registry.yaml (D-23, D-25): one per metric and analysis, plus
explain_change and cannot_answer. Read-only.

Scope is never a tool argument. The server passes the view's scope to `execute`; a tool's
optional `region` can only narrow a national view, and a region outside the view is refused with
the out-of-scope message (OutOfScope), never rewritten. Arguments are validated against JSON
schemas whose enums come from the registry and the data (metric names, regions, periods).
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta

import duckdb

from app.auth.scope import Scope, find_region, refuse
from app.core.db import read_dates
from app.core.errors import InvalidRequest
from app.core.periods import (
    DataDates,
    PeriodError,
    complete_weeks,
    fy_quarter,
    previous_period,
)
from app.metrics.registry import load_analyses, load_registry
from app.services.analysis_service import run_analysis
from app.services.explain_service import explain_change
from app.services.metric_service import compute_metric

CANNOT_ANSWER = "cannot_answer"

# Topics the registry deliberately does not cover yet, with the honest answer for each.
NOT_BUILT = {
    "competitor_price": (
        "Competitor price comparison is not built yet: it is the first add-back (scraping the "
        "price tracker), designed but not implemented."
    ),
    "freight": (
        "Freight cost per case is not available yet: it arrives with the freight ingest from "
        "the carrier billing API."
    ),
    "other": "I can't answer that yet: it is not one of the governed metrics or analyses.",
}


class RegionNotFound(InvalidRequest):
    """The question names a region that does not exist (e.g. Antarctica)."""


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    input_schema: dict
    run: Callable[[duckdb.DuckDBPyConnection, Scope, dict], dict]

    def spec(self) -> dict:
        """The tool definition sent to the LLM."""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }


# --- enums from the data window ---


def period_enum(dates: DataDates) -> list[str]:
    """Every period spec the tools accept: named periods, FY quarters and years, months and
    complete weeks inside the data window."""
    named = ["last_week", "previous_week", "last_month", "last_quarter", "all_time", "weeks:13"]
    quarters, years, months = [], [], []
    d = dates.data_start.replace(day=1)
    while d <= dates.as_of:
        q, fy = fy_quarter(d)
        for label, bucket in ((f"Q{q} FY{fy:02d}", quarters), (f"FY{fy:02d}", years)):
            if label not in bucket:
                bucket.append(label)
        months.append(f"month:{d:%Y-%m}")
        d = (d + timedelta(days=32)).replace(day=1)
    weeks = [f"week:{w.isoformat()}" for w in complete_weeks(dates.data_start, dates.as_of)]
    return named + quarters + years + months + weeks


def region_enum(con: duckdb.DuckDBPyConnection) -> list[str]:
    return [
        r for (r,) in con.execute("SELECT region_name FROM clean.regions ORDER BY 1").fetchall()
    ]


def _param_schema(p) -> dict:
    t = "integer" if p.type is int else "number"
    return {"type": t, "minimum": p.min, "maximum": p.max, "default": p.default}


def _base_props(periods: list[str], regions: list[str], default_period: str) -> dict:
    return {
        "period": {
            "type": "string",
            "enum": periods,
            "default": default_period,
            "description": "Reporting period. FY runs April-March (Q1 FY27 = Apr-Jun 2026).",
        },
        "region": {
            "type": "string",
            "enum": regions,
            "description": (
                "Only to narrow a national view to one region. The view's scope is set by the "
                "server; asking for a region outside it is refused."
            ),
        },
    }


def _schema(props: dict, required: tuple[str, ...] = ()) -> dict:
    return {
        "type": "object",
        "properties": props,
        "required": list(required),
        "additionalProperties": False,
    }


# --- validation (the subset of JSON Schema the tools use) ---


def validate(schema: dict, args: dict, tool: str) -> dict:
    if not isinstance(args, dict):
        raise InvalidRequest(f"{tool}: arguments must be an object")
    props = schema["properties"]
    unknown = set(args) - props.keys()
    if unknown:
        raise InvalidRequest(f"{tool} does not take {sorted(unknown)}")
    for req in schema["required"]:
        if req not in args:
            raise InvalidRequest(f"{tool} needs {req!r}")
    out = {}
    for key, value in args.items():
        spec = props[key]
        if "enum" in spec and value not in spec["enum"]:
            if key == "region":
                raise RegionNotFound(
                    f"There is no region called {value!r}; known regions: "
                    f"{', '.join(spec['enum'])}."
                )
            raise InvalidRequest(f"{tool}: {key} must be one of the allowed values, got {value!r}")
        if spec["type"] in ("integer", "number"):
            if isinstance(value, bool) or not isinstance(value, int | float):
                raise InvalidRequest(f"{tool}: {key} must be a number")
            if spec["type"] == "integer" and int(value) != value:
                raise InvalidRequest(f"{tool}: {key} must be a whole number")
            if not spec["minimum"] <= value <= spec["maximum"]:
                raise InvalidRequest(
                    f"{tool}: {key} must be between {spec['minimum']} and {spec['maximum']}"
                )
        if spec["type"] == "string" and not isinstance(value, str):
            raise InvalidRequest(f"{tool}: {key} must be a string")
        out[key] = value
    return out


def effective_scope(con: duckdb.DuckDBPyConnection, view: Scope, region: str | None) -> Scope:
    """The view's scope, optionally narrowed to one region when the view is national."""
    if region is None:
        return view
    rid, name = find_region(con, region)
    if view.region_id is None:
        return Scope(rid, name)
    if rid != view.region_id:
        raise refuse(view)
    return view


# --- runners: formatted values and pre-computed changes alongside raw numbers ---


def _metric_runner(name: str):
    def run(con, scope: Scope, args: dict) -> dict:
        period = args.get("period", "last_month")
        params = {k: args[k] for k in ("tolerance", "on_time_minutes") if k in args}
        res = compute_metric(
            con, name, scope=scope, period=period, breakdown=args.get("breakdown"), params=params
        )
        out = {
            "metric": name,
            "label": res.metric.label,
            "scope": scope.label,
            "period": res.period.label,
            "period_range": res.period.range_label,
            "value": res.total.formatted,
            "value_raw": res.total.value,
            "count": res.total.count,
            "count_noun": res.metric.count_noun,
            "params": res.params,
        }
        try:
            prev_p = previous_period(res.period, res.dates)
        except PeriodError:
            prev_p = None
        if prev_p is not None:
            prev = compute_metric(
                con, name, scope=scope,
                period=f"{prev_p.start.isoformat()}..{prev_p.end.isoformat()}", params=params,
            ).total  # fmt: skip
            out["previous"] = {
                "period": prev_p.label,
                "value": prev.formatted,
                "value_raw": prev.value,
            }
            if prev.value is not None and res.total.value is not None:
                scale = 100 if res.metric.unit == "percent" else 1
                delta = (res.total.value - prev.value) * scale
                unit = " pts" if scale == 100 else ""
                out["change"] = {"formatted": f"{delta:+.1f}{unit}".replace("-", "−"),
                                 "raw": delta}  # fmt: skip
        if res.breakdown:
            out["breakdown"] = res.breakdown
            out["rows"] = [
                {"label": r.label, "value": r.formatted, "value_raw": r.value, "count": r.count}
                for r in res.rows
            ]
        if res.metric.caveat:
            out["caveat"] = res.metric.caveat["text"]
        return out

    return run


def _analysis_runner(name: str):
    def run(con, scope: Scope, args: dict) -> dict:
        params = {k: v for k, v in args.items() if k != "period"}
        return run_analysis(con, name, scope=scope, period=args.get("period"), params=params)

    return run


def _explain_runner(con, scope: Scope, args: dict) -> dict:
    r = explain_change(
        con, args.get("metric", "fill_rate_cases"), scope=scope,
        period=args.get("period", "last_week"),
    )  # fmt: skip
    return {k: v for k, v in r.items() if k not in ("definition",)}


def _cannot_answer_runner(con, scope: Scope, args: dict) -> dict:
    return {"status": CANNOT_ANSWER, **args}


# --- the tool set ---


def build_tools(con: duckdb.DuckDBPyConnection) -> dict[str, Tool]:
    dates = read_dates(con)
    periods, regions = period_enum(dates), region_enum(con)
    metrics, analyses = load_registry(), load_analyses()
    tools: dict[str, Tool] = {}

    for m in metrics.values():
        props = _base_props(periods, regions, "last_month")
        props["breakdown"] = {"type": "string", "enum": list(m.breakdowns),
                              "description": "Optional: one breakdown dimension."}  # fmt: skip
        props |= {p: _param_schema(spec) for p, spec in m.params.items()}
        tools[m.name] = Tool(m.name, m.description, _schema(props), _metric_runner(m.name))

    for a in analyses.values():
        props = _base_props(periods, regions, a.default_period)
        props |= {p: _param_schema(spec) for p, spec in a.params.items()}
        tools[a.name] = Tool(a.name, a.description, _schema(props), _analysis_runner(a.name))

    props = _base_props(periods, regions, "last_week")
    props["metric"] = {"type": "string", "enum": list(metrics), "default": "fill_rate_cases"}
    tools["explain_change"] = Tool(
        "explain_change",
        "Explain why a metric changed between a period and the previous one. Compares the two "
        "against a noise floor (2 x the weekly standard deviation for the view); below it, says "
        "there was no meaningful change; above it, gives the contributions of order status "
        "(including no-stock cancellations), warehouses and routes, and says whether the change "
        "is concentrated or spread. Use for 'why did X drop/rise' questions.",
        _schema(props, ("metric",)),
        _explain_runner,
    )

    tools[CANNOT_ANSWER] = Tool(
        CANNOT_ANSWER,
        "Use when no other tool answers the question (e.g. profit, forecasts, competitor prices, "
        "freight cost). Name the topic and the closest governed metric or analysis, if any. The "
        "server writes the reply and logs the question.",
        _schema(
            {
                "topic": {"type": "string", "enum": list(NOT_BUILT)},
                "closest": {"type": "string", "enum": [*metrics, *analyses, "none"]},
            },
            ("topic", "closest"),
        ),
        _cannot_answer_runner,
    )
    return tools


def execute(
    con: duckdb.DuckDBPyConnection, tools: dict[str, Tool], view: Scope, name: str, args: dict
) -> dict:
    """Validate a tool call, resolve its scope against the view, and run it. Raises OutOfScope
    for a region outside the view and InvalidRequest (RegionNotFound) for bad arguments."""
    if name not in tools:
        raise InvalidRequest(f"unknown tool {name!r}")
    tool = tools[name]
    clean = validate(tool.input_schema, args or {}, name)
    scope = effective_scope(con, view, clean.pop("region", None))
    return tool.run(con, scope, clean)
