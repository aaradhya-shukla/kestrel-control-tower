from fastapi import APIRouter, HTTPException, Request

from app.api.deps import Con, ScopeDep
from app.metrics.registry import load_analyses
from app.services.analysis_service import run_analysis

router = APIRouter(prefix="/analyses", tags=["analyses"])


@router.get("/{name}")
def get_analysis(name: str, request: Request, con: Con, scope: ScopeDep, period: str | None = None):
    """Any governed analysis. Its own parameters (n, min_orders, threshold_min, share, ...) are
    passed as query parameters and validated against the registry."""
    if name not in load_analyses():
        known = ", ".join(load_analyses())
        raise HTTPException(404, f"unknown analysis {name!r}; known analyses: {known}")
    params = {k: v for k, v in request.query_params.items() if k not in ("region", "period")}
    return run_analysis(con, name, scope=scope, period=period, params=params)
