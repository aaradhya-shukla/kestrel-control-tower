from fastapi import APIRouter, HTTPException

from app.api.deps import Con, ScopeDep
from app.metrics.registry import load_analyses
from app.services.analysis_service import RUNNERS

router = APIRouter(prefix="/analyses", tags=["analyses"])


@router.get("/lowest_fill_outlets")
def lowest_fill_outlets(
    con: Con,
    scope: ScopeDep,
    period: str = "last_month",
    n: int | None = None,
    min_orders: int | None = None,
) -> dict:
    params = {k: v for k, v in {"n": n, "min_orders": min_orders}.items() if v is not None}
    return RUNNERS["lowest_fill_outlets"](con, scope=scope, period=period, params=params)


@router.get("/{name}")
def unknown_analysis(name: str) -> dict:
    known = ", ".join(load_analyses())
    raise HTTPException(404, f"unknown analysis {name!r}; known analyses: {known}")
