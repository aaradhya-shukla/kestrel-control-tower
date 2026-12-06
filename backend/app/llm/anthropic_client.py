"""The Anthropic implementation of the LLM interface (D-25): one Messages API call per turn of
the ask loop, with the governed tools. Model from ANTHROPIC_MODEL (default claude-sonnet-5-5).

- Tool choice stays "auto" (forced tool use is rejected on current models); the server validates
  every tool call against its schema anyway.
- The assistant's content is echoed back unchanged on the next turn: thinking blocks must not be
  edited or dropped within a conversation.
- All tool results of a turn go back in one user message; failed calls carry is_error.
- A safety decline (stop_reason "refusal") becomes a declined reply. Server-side fallback
  (fallbacks: "default") is enabled on the models that support it, so a decline in some
  categories is retried on another model inside the same call.
"""

import json
import logging

import anthropic

from app.llm.client import LLMReply, LLMUnavailable, ToolCall

log = logging.getLogger("kestrel.llm")

MAX_TOKENS = 16000
# Server-side fallback, per https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback:
# `fallbacks: "default"` with the `server-side-fallback-2026-07-01` beta header retries a refusal
# on another model inside the same call. Of the current models, Claude Haiku 5.5 is the only one
# without it. If the API rejects it anyway (a 400 that mentions fallback), complete() retries
# the request once without it.
FALLBACK_BETA = "server-side-fallback-2026-07-01"
FALLBACK_MODELS = {"claude-sonnet-5-5", "claude-opus-5-5", "claude-opus-5", "claude-fable-5-1"}


def to_anthropic(messages: list[dict]) -> list[dict]:
    """Provider-neutral messages -> Messages API messages."""
    out: list[dict] = []
    for m in messages:
        if m["role"] == "user":
            out.append({"role": "user", "content": m["content"]})
        elif m["role"] == "assistant":
            content = m.get("raw")
            if content is None:
                content = ([{"type": "text", "text": m["content"]}] if m.get("content") else []) + [
                    {"type": "tool_use", "id": c["id"], "name": c["name"], "input": c["args"]}
                    for c in m.get("tool_calls", [])
                ]
            out.append({"role": "assistant", "content": content})
        elif m["role"] == "tool":
            block = {
                "type": "tool_result",
                "tool_use_id": m["tool_call_id"],
                "content": m["content"],
            }
            if m.get("is_error"):
                block["is_error"] = True
            prev = out[-1] if out else None
            if prev and prev["role"] == "user" and isinstance(prev["content"], list):
                prev["content"].append(block)  # one user message for all results of a turn
            else:
                out.append({"role": "user", "content": [block]})
    return out


class AnthropicClient:
    def __init__(self, *, api_key: str, model: str, http_client=None, max_retries: int = 2):
        self.model = model
        kwargs = {"api_key": api_key, "max_retries": max_retries, "timeout": 120.0}
        if http_client is not None:
            kwargs["http_client"] = http_client
        self._client = anthropic.Anthropic(**kwargs)

    def complete(self, *, system: str, messages: list[dict], tools: list[dict]) -> LLMReply:
        request = {
            "model": self.model,
            "max_tokens": MAX_TOKENS,
            "system": system,
            "tools": tools,
            "messages": to_anthropic(messages),
        }
        if self.model in FALLBACK_MODELS:
            request |= {"betas": [FALLBACK_BETA], "fallbacks": "default"}
        try:
            try:
                response = self._client.beta.messages.create(**request)
            except anthropic.BadRequestError as e:
                if "fallbacks" not in request or "fallback" not in str(e).lower():
                    raise
                log.warning("server-side fallback rejected; retried without it")
                request = {k: v for k, v in request.items() if k not in ("betas", "fallbacks")}
                response = self._client.beta.messages.create(**request)
        except anthropic.AuthenticationError as e:
            raise LLMUnavailable("authentication failed: check ANTHROPIC_API_KEY") from e
        except anthropic.RateLimitError as e:
            raise LLMUnavailable("rate limited by the Anthropic API; try again shortly") from e
        except anthropic.APIStatusError as e:
            raise LLMUnavailable(f"Anthropic API error {e.status_code}: {e.message}") from e
        except anthropic.APIConnectionError as e:
            raise LLMUnavailable("could not reach the Anthropic API") from e

        served_by = response.model  # the model that answered, after any fallback
        if response.stop_reason == "refusal":
            category = getattr(response.stop_details, "category", None)
            reason = f" ({category})" if category else ""
            return LLMReply(
                text=f"The model declined to answer this question{reason}.",
                refused=True,
                served_by=served_by,
            )

        text = "".join(b.text for b in response.content if b.type == "text").strip() or None
        calls = tuple(
            ToolCall(b.id, b.name, json.loads(json.dumps(b.input)))
            for b in response.content
            if b.type == "tool_use"
        )
        raw = [b.model_dump(mode="json", exclude_none=True) for b in response.content]
        return LLMReply(text=text, tool_calls=calls, raw=raw, served_by=served_by)
