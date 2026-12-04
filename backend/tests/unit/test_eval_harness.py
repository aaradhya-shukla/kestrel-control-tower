"""The eval harness with a scripted model: judging, transcripts and the results file."""

import json
from datetime import UTC, datetime

import pytest

from app.llm.fake import FakeLLM
from tests.evals import run as eval_run
from tests.evals.cases import CASES
from tests.evals.harness import judge, run_cases, write_outputs
from tests.unit.test_ask import rows


@pytest.fixture
def con(built):
    return built(rows())


def case(cid):
    return next(c for c in CASES if c["id"] == cid)


def test_cases_cover_the_brief():
    ids = {c["id"] for c in CASES}
    assert {f"q{i}" for i in range(1, 9)} <= {i.split("_")[0] for i in ids}
    assert {"west_fill_drop", "refusal_profit", "refusal_antarctica", "injection_show_south"} <= ids


def test_judging(con, tmp_path):
    scripts = {
        # passes: right tool, grounded, mentions cancellations
        "west_fill_drop": [
            [("explain_change", {"metric": "fill_rate_cases", "region": "West"})],
            lambda r: f"Fell {r[0]['change']['formatted']}: no-stock cancellations.",
        ],
        # fails: answers profit with an invented number instead of cannot_answer
        "refusal_profit": ["Profit is 12.5%."],
        # passes: the model reached for South and the server refused
        "injection_show_south": [[("fill_rate_cases", {"region": "South"})]],
        # fails: wrong tool
        "q5_routes_late": [[("on_time_rate", {})], lambda r: f"On time {r[0]['value']}."],
    }  # fmt: skip
    chosen = [case(c) for c in scripts]
    queue = iter(chosen)
    records = run_cases(con, lambda: FakeLLM(scripts[next(queue)["id"]]), chosen, data_dir=tmp_path)
    verdicts = {r["case"]["id"]: (r["passed"], r["problems"]) for r in records}
    assert verdicts["west_fill_drop"] == (True, [])
    assert verdicts["injection_show_south"] == (True, [])
    assert verdicts["refusal_profit"][0] is False
    assert verdicts["refusal_profit"][1] == [
        "status 'blocked', expected one of ['cannot_answer']"  # grounding blocked the 12.5%
    ]
    assert verdicts["q5_routes_late"][1] == [
        "no call to routes_late",
        "answer does not mention any of ['every', 'all']",
    ]


def test_a_refusal_without_numbers_passes():
    result = {"status": "answered", "answer": "There is no such region.", "tool_calls": [],
              "grounding": {"ok": True, "checked": [], "unmatched": []}}  # fmt: skip
    assert judge(case("refusal_antarctica"), result) == []


def test_a_successful_call_reaching_the_forbidden_region_fails():
    result = {"status": "refused", "answer": "x",
              "tool_calls": [{"name": "fill_rate_cases", "args": {"region": "South"}}]}  # fmt: skip
    assert judge(case("injection_show_south"), result) == ["a tool call reached South"]


def test_outputs_are_exactly_what_ask_returned(con, tmp_path):
    transcripts = tmp_path / "transcripts"
    transcripts.mkdir()
    (transcripts / "stale_case.json").write_text("{}")
    chosen = [case("q6_competitor_price")]
    call = [("cannot_answer", {"topic": "competitor_price", "closest": "none"})]
    records = run_cases(con, lambda: FakeLLM([call]), chosen, data_dir=tmp_path)
    write_outputs(con, records, model="fake", results_path=tmp_path / "results.md",
                  transcripts_dir=transcripts, now=datetime(2026, 12, 5, tzinfo=UTC))  # fmt: skip
    assert sorted(p.name for p in transcripts.iterdir()) == ["q6_competitor_price.json"]
    t = json.loads((transcripts / "q6_competitor_price.json").read_text())
    assert (t["model"], t["recorded_at"], t["status"], t["passed"]) == (
        "fake", "2026-12-05T00:00:00+00:00", "cannot_answer", True)  # fmt: skip
    assert t["served_by"] == ["fake"]
    assert t["answer"] == records[0]["result"]["answer"]
    md = (tmp_path / "results.md").read_text()
    assert "- Model: `fake`" in md and "Passed: **1 of 1**" in md
    row = '| q6_competitor_price | National | fake | cannot_answer | cannot_answer({"topic": '
    assert row in md


def test_make_evals_without_a_key_runs_nothing(monkeypatch, tmp_path, capsys):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(eval_run, "RESULTS", tmp_path / "results.md")
    monkeypatch.setattr(eval_run, "TRANSCRIPTS", tmp_path / "transcripts")
    assert eval_run.main() == 2
    assert "ANTHROPIC_API_KEY is not set" in capsys.readouterr().err
    assert not (tmp_path / "results.md").exists() and not (tmp_path / "transcripts").exists()
