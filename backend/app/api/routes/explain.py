from fastapi import APIRouter

from app.api.deps import Con, ScopeDep
from app.services.explain_service import explain_change

router = APIRouter(tags=["explain"])


@router.get("/explain")
def explain(con: Con, scope: ScopeDep, metric: str = "fill_rate_cases", period: str = "last_week"):
    """Compare the period with the previous one; below the noise floor say so, above it
    decompose by order status, warehouse and route (D-24)."""
    return explain_change(con, metric, scope=scope, period=period)
