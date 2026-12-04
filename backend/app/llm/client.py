"""The LLM behind ask-anything, as a small interface (D-25): the ask loop only needs
`complete(system, messages, tools) -> reply`. FakeLLM implements it for tests and CI; the
Anthropic client (model from ANTHROPIC_MODEL) implements it for real use.

Messages are provider-neutral:
    {"role": "user", "content": str}
    {"role": "assistant", "content": str | None, "tool_calls": [{"id", "name", "args"}],
     "raw": provider content to echo back unchanged (e.g. thinking blocks), or None}
    {"role": "tool", "tool_call_id": str, "name": str, "content": str (JSON), "is_error": bool}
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
    # the model declined (e.g. a safety classifier); `text` then holds the reason, if any
    refused: bool = False
    # provider content to send back unchanged on the next turn (thinking blocks must not change)
    raw: list | None = None
    # the model that produced this turn: differs from the requested one when a fallback ran
    served_by: str | None = None


class LLMClient(Protocol):
    model: str

    def complete(self, *, system: str, messages: list[dict], tools: list[dict]) -> LLMReply: ...


class LLMNotConfigured(RuntimeError):
    pass


class LLMUnavailable(RuntimeError):
    """The LLM call failed (auth, rate limit, network, server error)."""


NO_KEY_MESSAGE = (
    "Ask-anything needs ANTHROPIC_API_KEY in .env (then restart). Until then, the ask screen "
    "shows the recorded answers in docs/transcripts/, if any have been recorded."
)


def get_llm() -> LLMClient:
    """FastAPI dependency. Tests override it with a FakeLLM."""
    settings = get_settings()
    if not settings.anthropic_api_key:
        raise LLMNotConfigured(NO_KEY_MESSAGE)
    from app.llm.anthropic_client import AnthropicClient

    return AnthropicClient(api_key=settings.anthropic_api_key, model=settings.anthropic_model)
