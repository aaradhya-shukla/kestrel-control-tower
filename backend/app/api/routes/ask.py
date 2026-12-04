from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.deps import Con, ScopeDep
from app.core.config import get_settings
from app.llm.client import LLMClient, get_llm
from app.services.ask_service import ask

router = APIRouter(tags=["ask"])


class Question(BaseModel):
    question: str


@router.post("/ask")
def ask_route(
    body: Question, con: Con, scope: ScopeDep, llm: Annotated[LLMClient, Depends(get_llm)]
):
    """Ask a plain-English question in the current view (`region` sets the view)."""
    return ask(con, body.question, view=scope, llm=llm, data_dir=get_settings().data_dir)
