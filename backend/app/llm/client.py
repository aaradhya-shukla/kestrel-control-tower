"""The LLM behind ask-anything, as a small interface (D-25): the ask loop only needs
`complete(system, messages, tools) -> reply`. FakeLLM implements it for tests and CI; the
Anthropic client (model from ANTHROPIC_MODEL) implements it for real use.

Messages are provider-neutral:
    {"role": "user", "content": str}
    {"role": "assistant", "content": str | None, "tool_calls": [{"id", "name", "args"}]}
    {"role": "tool", "tool_call_id": str, "name": str, "content": str (JSON)}
"""

from dataclasses import dataclass, field
from typing import Protocol

from app.core.config import get_settings


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    args: dict


@dataclass(frozen=True)
class LLMReply:
    text: str | None = None
    tool_calls: tuple[ToolCall, ...] = field(default_factory=tuple)


class LLMClient(Protocol):
    model: str

    def complete(self, *, system: str, messages: list[dict], tools: list[dict]) -> LLMReply: ...


class LLMNotConfigured(RuntimeError):
    pass


def get_llm() -> LLMClient:
    """FastAPI dependency. Tests override it with a FakeLLM."""
    if not get_settings().anthropic_api_key:
        raise LLMNotConfigured(
            "Ask-anything needs ANTHROPIC_API_KEY in .env. Without it, see the committed answers "
            "to the sample questions in docs/transcripts/."
        )
    raise LLMNotConfigured("The Anthropic client is not connected yet (ask-anything part 2).")
