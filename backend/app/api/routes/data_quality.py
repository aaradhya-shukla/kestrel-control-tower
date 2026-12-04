from fastapi import APIRouter

from app.api.deps import Con
from app.core.db import read_dates
from app.core.errors import InvalidRequest
from app.services.data_quality import findings
from app.services.metric_service import built_at

router = APIRouter(tags=["data-quality"])


@router.get("/data-quality")
def data_quality(con: Con, region: str | None = None) -> dict:
    """National only: findings describe the source data as a whole. A region scope is refused,
    not ignored, so a regional view never shows national counts as if they were its own."""
    if region is not None:
        raise InvalidRequest("/data-quality is national and does not take a region scope")
    return {
        "scope": "national",
        "findings": findings(con),
        "as_of": read_dates(con).as_of.isoformat(),
        "data_built_at": built_at(con),
    }
