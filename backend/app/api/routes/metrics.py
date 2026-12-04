from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.api.deps import Con, ScopeDep
from app.core.db import current_dates
from app.metrics.registry import load_registry
from app.services.metric_service import compute_metric, compute_sensitivity

router = APIRouter(prefix="/metrics", tags=["metrics"])

Opt = Annotated[str | None, Query()]


def _known(name: str) -> None:
    if name not in load_registry():
        raise HTTPException(404, f"unknown metric {name!r}; see /metrics for the list")


def _filters(**given: str | None) -> dict:
    # `filter_region` narrows within the scope; `region` (the scope) is resolved in deps
    names = {"filter_region": "region"}
    return {names.get(k, k): v for k, v in given.items() if v is not None}


def _params(tolerance: float | None, on_time_minutes: int | None) -> dict:
    p = {"tolerance": tolerance, "on_time_minutes": on_time_minutes}
    return {k: v for k, v in p.items() if v is not None}


@router.get("")
def list_metrics() -> dict:
    return {
        "metrics": [
            {
                "name": m.name,
                "label": m.label,
                "definition": m.description,
                "unit": m.unit,
                "date_basis": m.date_basis,
                "breakdowns": list(m.breakdowns),
                "filters": list(m.filters),
                "params": {k: p.default for k, p in m.params.items()},
                "headline": m.headline,
                "indicative": m.caveat is not None,
                "caveat": m.caveat,
                "owner": m.owner,
            }
            for m in load_registry().values()
        ],
        "as_of": (d := current_dates()) and d.as_of.isoformat(),
    }


@router.get("/{name}")
def get_metric(
    name: str,
    con: Con,
    scope: ScopeDep,
    period: str = "all_time",
    breakdown: Opt = None,
    filter_region: Opt = None,
    warehouse: Opt = None,
    route: Opt = None,
    outlet: Opt = None,
    channel: Opt = None,
    category: Opt = None,
    tolerance: float | None = None,
    on_time_minutes: int | None = None,
) -> dict:
    _known(name)
    return compute_metric(
        con,
        name,
        scope=scope,
        period=period,
        breakdown=breakdown,
        filters=_filters(
            filter_region=filter_region,
            warehouse=warehouse,
            route=route,
            outlet=outlet,
            channel=channel,
            category=category,
        ),
        params=_params(tolerance, on_time_minutes),
    ).to_dict()


@router.get("/{name}/sensitivity")
def get_sensitivity(
    name: str,
    con: Con,
    scope: ScopeDep,
    period: str = "all_time",
    on_time_minutes: int | None = None,
) -> dict:
    _known(name)
    params = _params(None, on_time_minutes)
    table = compute_sensitivity(con, name, scope=scope, period=period, params=params)
    # the headline total uses the same window as the table, at the default tolerance
    base = compute_metric(con, name, scope=scope, period=period, params=params).to_dict()
    base.pop("rows")
    return {**base, "sensitivity": [{"tolerance": t, **row.to_dict()} for t, row in table]}
