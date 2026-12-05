"""Every scripted call in the tool dry run succeeds on the real store, and covers every
sample question and the West question."""

from tests.evals.cases import CASES
from tests.evals.dry_run import CALLS, run_calls


def test_dry_run_covers_the_sample_questions_and_west():
    ids = {c["id"] for c in CASES if c["id"].startswith("q") or c["id"] == "west_fill_drop"}
    assert set(CALLS) == ids


def test_every_scripted_call_runs_and_uses_the_expected_tool(db):
    expected = {c["id"]: c["expect"]["tools"] for c in CASES}
    records = run_calls(db)
    assert len(records) == 9
    for r in records:
        assert r["tool"] in expected[r["id"]], r["id"]
        assert "error" not in r["output"], (r["id"], r["output"])
