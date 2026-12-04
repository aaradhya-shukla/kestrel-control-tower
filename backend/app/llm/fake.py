"""A scripted LLM for tests and CI (no network). Each `complete` call takes the next step:

[("tool_name", {...args}), ...]   -> the model calls these tools
"text"                            -> the model answers with this text
callable(tool_results) -> str     -> the model answers from the tool results so far
"""

import json
from collections.abc import Callable

from app.llm.client import LLMReply, ToolCall

Step = list[tuple[str, dict]] | str | Callable[[list[dict]], str]


class FakeLLM:
    model = "fake"

    def __init__(self, script: list[Step]):
        self.script = list(script)
        self.calls: list[dict] = []  # what the model was sent, for assertions

    def complete(self, *, system: str, messages: list[dict], tools: list[dict]) -> LLMReply:
        self.calls.append({"system": system, "messages": list(messages), "tools": tools})
        if not self.script:
            return LLMReply(text="I have nothing more to add.", served_by=self.model)
        step = self.script.pop(0)
        if isinstance(step, list):
            n = len(self.calls)
            return LLMReply(
                tool_calls=tuple(ToolCall(f"call_{n}_{i}", name, args)
                                 for i, (name, args) in enumerate(step)),
                served_by=self.model,
            )  # fmt: skip
        if callable(step):
            results = [json.loads(m["content"]) for m in messages if m["role"] == "tool"]
            return LLMReply(text=step(results), served_by=self.model)
        return LLMReply(text=step, served_by=self.model)
