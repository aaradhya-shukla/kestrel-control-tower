from fastapi import APIRouter, HTTPException

from app.api.deps import Con, ScopeDep
from app.metrics.registry import load_analyses
from app.services.analysis_service import run_ranking

router = APIRouter(prefix="/analyses", tags=["analyses"])


@router.get("/{name}")
def get_analysis(
    name: str,
    con: Con,
    scope: ScopeDep,
    period: str = "last_month",
    n: int | None = None,
    min_orders: int | None = None,
) -> dict:
    if name not in load_analyses():
        known = ", ".join(load_analyses())
        raise HTTPException(404, f"unknown analysis {name!r}; known analyses: {known}")
    params = {k: v for k, v in {"n": n, "min_orders": min_orders}.items() if v is not None}
    return run_ranking(con, name, scope=scope, period=period, params=params)
