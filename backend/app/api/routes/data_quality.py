from fastapi import APIRouter

from app.api.deps import Con
from app.core.periods import AS_OF
from app.services.data_quality import findings
from app.services.metric_service import built_at

router = APIRouter(tags=["data-quality"])


@router.get("/data-quality")
def data_quality(con: Con) -> dict:
    return {"findings": findings(con), "as_of": AS_OF.isoformat(), "data_built_at": built_at(con)}
