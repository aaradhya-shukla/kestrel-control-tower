"""Governed analyses (D-23): fixed questions over the marts, with the same server-injected scope
and period rules as the metrics."""

import duckdb

from app.auth.scope import NATIONAL, Scope
from app.core.db import read_dates
from app.core.errors import InvalidRequest
from app.core.periods import resolve_period
from app.metrics.registry import Analysis, load_analyses
from app.services.metric_service import bind_params, built_at


def get_analysis(name: str) -> Analysis:
    analyses = load_analyses()
    if name not in analyses:
        raise InvalidRequest(f"unknown analysis {name!r}; known analyses: {', '.join(analyses)}")
    return analyses[name]


def lowest_fill_outlets(
    con: duckdb.DuckDBPyConnection,
    *,
    scope: Scope = NATIONAL,
    period: str = "last_month",
    params: dict | None = None,
) -> dict:
    analysis = get_analysis("lowest_fill_outlets")
    bound = bind_params(analysis.name, analysis.params, params)
    dates = read_dates(con)
    p = resolve_period(period, dates)
    cur = con.execute(
        analysis.sql,
        {
            "start": p.start,
            "end": p.end,
            "scope_region_id": scope.region_id,
            "min_orders": bound["min_orders"],
        },
    )
    names = [d[0] for d in cur.description]
    outlets = [dict(zip(names, r, strict=True)) for r in cur.fetchall()]
    eligible = [o for o in outlets if o["status"] == "eligible"]
    rows = [
        {
            "rank": i,
            "outlet_code": o["outlet_code"],
            "outlet_name": o["outlet_name"],
            "city": o["city"],
            "region": o["region"],
            "orders": o["orders"],
            "ordered_cases": o["ordered_cases"],
            "delivered_cases": o["delivered_cases"],
            "cases_short": o["cases_short"],
            "value": o["fill"],
            "formatted": "n/a" if o["fill"] is None else f"{o['fill'] * 100:.1f}%",
        }
        for i, o in enumerate(eligible[: bound["n"]], start=1)
    ]
    excluded = {
        status: sum(o["status"] == status for o in outlets)
        for status in ("closed_or_deleted", "below_min_orders")
    }
    return {
        "analysis": analysis.name,
        "label": analysis.label,
        "definition": analysis.description,
        "note": analysis.note,
        "scope": scope.to_dict(),
        "period": p.to_dict(),
        "params": bound,
        "rows": rows,
        "eligible_outlets": len(eligible),
        "excluded_outlets": excluded,
        "as_of": dates.as_of.isoformat(),
        "data_built_at": built_at(con),
    }


RUNNERS = {"lowest_fill_outlets": lowest_fill_outlets}
