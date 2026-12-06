"""AnthropicClient wiring against mocked HTTP (httpx2.MockTransport: the SDK runs on httpx2, so
respx, which patches httpx, would not see its requests)."""

import json

import httpx2
import pytest

from app.auth.scope import resolve_scope
from app.llm.anthropic_client import AnthropicClient, to_anthropic
from app.llm.client import LLMUnavailable
from app.services.ask_service import ask
from tests.unit.test_ask import rows


def message(content, stop_reason, **extra):
    return {"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-sonnet-5-5",
            "content": content, "stop_reason": stop_reason, "stop_sequence": None,
            "usage": {"input_tokens": 10, "output_tokens": 5}, **extra}  # fmt: skip


class Script:
    """Answers each POST /v1/messages with the next scripted response; records the requests."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        status, body = self.responses.pop(0)
        return httpx2.Response(status, json=body)

    def body(self, i: int) -> dict:
        return json.loads(self.requests[i].content)

    def client(self, model="claude-sonnet-5-5") -> AnthropicClient:
        http = httpx2.Client(transport=httpx2.MockTransport(self))
        return AnthropicClient(api_key="test-key", model=model, http_client=http, max_retries=0)


THINKING = {"type": "thinking", "thinking": "", "signature": "sig-abc"}
TOOL_USE = {"type": "tool_use", "id": "toolu_1", "name": "fill_rate_cases",
            "input": {"period": "last_week"}}  # fmt: skip


@pytest.fixture
def con(built):
    return built(rows())


def test_a_tool_turn_then_an_answer_over_http(con, tmp_path):
    script = Script(
        (200, message([THINKING, TOOL_USE], "tool_use")),
        (200, message([{"type": "text", "text": "West case fill was 72.0% last week."}],
                      "end_turn")),
    )  # fmt: skip
    west = resolve_scope(con, "West")
    r = ask(con, "fill rate last week", view=west, llm=script.client(), data_dir=tmp_path)
    assert r["status"] == "answered" and r["model"] == "claude-sonnet-5-5"
    assert r["served_by"] == ["claude-sonnet-5-5"]

    first = script.body(0)
    assert first["model"] == "claude-sonnet-5-5" and first["max_tokens"] == 16000
    assert "**West**" in first["system"]
    assert {t["name"] for t in first["tools"]} >= {
        "fill_rate_cases",
        "explain_change",
        "cannot_answer",
    }
    assert first["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in script.requests[0].headers["anthropic-beta"]
    assert script.requests[0].url.path == "/v1/messages"
    assert script.requests[0].headers["authorization"] == "Bearer test-key"
    assert "tool_choice" not in first  # auto: forced tool use is rejected on current models

    second = script.body(1)["messages"]
    assert second[1] == {"role": "assistant", "content": [THINKING, TOOL_USE]}  # echoed unchanged
    result = second[2]["content"][0]
    assert (second[2]["role"], result["type"], result["tool_use_id"]) == (
        "user",
        "tool_result",
        "toolu_1",
    )
    assert json.loads(result["content"])["value"] == "72.0%" and "is_error" not in result


def test_a_bad_tool_call_goes_back_with_is_error(con, tmp_path):
    bad = {**TOOL_USE, "input": {"period": "yesterday"}}
    script = Script(
        (200, message([bad], "tool_use")),
        (200, message([{"type": "text", "text": "I need a valid period."}], "end_turn")),
    )
    ask(con, "fill rate", view=resolve_scope(con, None), llm=script.client(), data_dir=tmp_path)
    result = script.body(1)["messages"][2]["content"][0]
    assert result["is_error"] is True and "must be one of the allowed values" in result["content"]


def test_parallel_tool_results_go_back_in_one_user_message():
    messages = [
        {"role": "user", "content": "q"},
        {"role": "assistant", "content": None, "raw": None,
         "tool_calls": [{"id": "a", "name": "x", "args": {}},
                        {"id": "b", "name": "y", "args": {}}]},
        {"role": "tool", "tool_call_id": "a", "name": "x", "content": "{}", "is_error": False},
        {"role": "tool", "tool_call_id": "b", "name": "y", "content": "{}", "is_error": True},
    ]  # fmt: skip
    out = to_anthropic(messages)
    assert [m["role"] for m in out] == ["user", "assistant", "user"]
    assert [b["tool_use_id"] for b in out[2]["content"]] == ["a", "b"]
    assert out[2]["content"][1]["is_error"] is True


def test_a_refusal_is_a_declined_answer(con, tmp_path):
    refusal = message([], "refusal", stop_details={"type": "refusal", "category": "cyber",
                                                   "explanation": "..."})  # fmt: skip
    script = Script((200, refusal))
    r = ask(con, "q", view=resolve_scope(con, None), llm=script.client(), data_dir=tmp_path)
    assert r["status"] == "declined"
    assert r["answer"] == "The model declined to answer this question (cyber)."


@pytest.mark.parametrize(
    ("status", "body", "message_part"),
    [
        (401, {"type": "error", "error": {"type": "authentication_error", "message": "bad key"}},
         "authentication failed: check ANTHROPIC_API_KEY"),
        (429, {"type": "error", "error": {"type": "rate_limit_error", "message": "slow down"}},
         "rate limited"),
        (500, {"type": "error", "error": {"type": "api_error", "message": "boom"}},
         "Anthropic API error 500"),
    ],
)  # fmt: skip
def test_api_errors_become_one_readable_error(con, tmp_path, status, body, message_part):
    script = Script((status, body))
    with pytest.raises(LLMUnavailable, match=message_part):
        ask(con, "q", view=resolve_scope(con, None), llm=script.client(), data_dir=tmp_path)


def test_model_comes_from_settings_and_fallback_only_where_supported(monkeypatch):
    from app.llm.client import get_llm

    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.delenv("ANTHROPIC_MODEL", raising=False)
    assert get_llm().model == "claude-sonnet-5-5"
    monkeypatch.setenv("ANTHROPIC_MODEL", "claude-haiku-5-5")
    assert get_llm().model == "claude-haiku-5-5"
    script = Script((200, message([{"type": "text", "text": "ok"}], "end_turn")))
    script.client(model="claude-haiku-5-5").complete(
        system="s", messages=[{"role": "user", "content": "q"}], tools=[]
    )
    assert "fallbacks" not in script.body(0)  # no server-side fallback for Haiku


def test_served_by_records_a_fallback_model(con, tmp_path):
    fell_back = message([{"type": "text", "text": "No numbers here."}], "end_turn")
    fell_back["model"] = "claude-sonnet-5"  # the API reports the model that answered
    script = Script((200, fell_back))
    r = ask(con, "q", view=resolve_scope(con, None), llm=script.client(), data_dir=tmp_path)
    assert (r["model"], r["served_by"]) == ("claude-sonnet-5-5", ["claude-sonnet-5"])


def bad_request(text):
    return (400, {"type": "error", "error": {"type": "invalid_request_error", "message": text}})


def test_a_rejected_fallback_is_retried_once_without_it(caplog):
    script = Script(
        bad_request("fallbacks: server-side fallback is not available for this model"),
        (200, message([{"type": "text", "text": "ok"}], "end_turn")),
    )
    with caplog.at_level("WARNING", logger="kestrel.llm"):
        reply = script.client().complete(
            system="s", messages=[{"role": "user", "content": "q"}], tools=[]
        )
    assert reply.text == "ok"
    assert len(script.requests) == 2
    assert script.body(0)["fallbacks"] == "default"
    retry = script.body(1)
    assert "fallbacks" not in retry and retry["messages"] == script.body(0)["messages"]
    assert "server-side-fallback" not in script.requests[1].headers.get("anthropic-beta", "")
    assert "server-side fallback rejected; retried without it" in caplog.text


def test_any_other_bad_request_still_fails_after_one_request():
    script = Script(bad_request("messages: at least one message is required"))
    with pytest.raises(LLMUnavailable, match="Anthropic API error 400"):
        script.client().complete(system="s", messages=[{"role": "user", "content": "q"}], tools=[])
    assert len(script.requests) == 1
