from fastapi import APIRouter

from app.api.deps import Con
from app.core.db import read_dates
from app.services.data_quality import findings
from app.services.metric_service import built_at

router = APIRouter(tags=["data-quality"])


@router.get("/data-quality")
def data_quality(con: Con) -> dict:
    return {
        "findings": findings(con),
        "as_of": read_dates(con).as_of.isoformat(),
        "data_built_at": built_at(con),
    }
