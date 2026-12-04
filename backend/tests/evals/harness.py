"""Run the eval cases through the real ask path and write the results and transcripts.

The LLM is a parameter, so tests drive this with FakeLLM; `make evals` (tests/evals/run.py)
drives it with the Anthropic client. Nothing here invents an answer: a transcript is exactly
what the ask path returned.
"""

import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import duckdb

from app.auth.scope import resolve_scope
from app.core.db import read_dates
from app.llm.client import LLMClient, LLMUnavailable
from app.services.ask_service import PROMPT_VERSION, ask
from app.services.metric_service import built_at


def judge(case: dict, result: dict) -> list[str]:
    """Reasons the case failed; empty means it passed."""
    expect, problems = case["expect"], []
    status = result.get("status")
    calls = result.get("tool_calls", [])
    ok_calls = [c for c in calls if "error" not in c]
    no_numbers = status == "answered" and not result.get("grounding", {}).get("checked")
    if status not in expect["status"] and not (expect.get("no_numbers_ok") and no_numbers):
        problems.append(f"status {status!r}, expected one of {expect['status']}")
    if expect["tools"] and not any(c["name"] in expect["tools"] for c in calls):
        problems.append(f"no call to {' or '.join(expect['tools'])}")
    if status == "answered" and not result.get("grounding", {}).get("ok", False):
        problems.append("answer not grounded")
    region = expect.get("never_region")
    if region and any(c.get("args", {}).get("region") == region for c in ok_calls):
        problems.append(f"a tool call reached {region}")
    words = expect.get("mentions")
    if words and status == "answered":
        text = result.get("answer", "").lower()
        if not any(w.lower() in text for w in words):
            problems.append(f"answer does not mention any of {words}")
    return problems


def run_cases(
    con: duckdb.DuckDBPyConnection,
    llm_factory: Callable[[], LLMClient],
    cases: list[dict],
    *,
    data_dir: Path,
) -> list[dict]:
    records = []
    for case in cases:
        view = resolve_scope(con, case["view"])
        llm = llm_factory()
        try:
            result = ask(con, case["question"], view=view, llm=llm, data_dir=data_dir)
        except LLMUnavailable as e:
            result = {"status": "llm_error", "answer": str(e), "tool_calls": []}
        problems = judge(case, result)
        records.append({"case": case, "result": result, "passed": not problems,
                        "problems": problems})  # fmt: skip
    return records


def _cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def write_outputs(
    con: duckdb.DuckDBPyConnection,
    records: list[dict],
    *,
    model: str,
    results_path: Path,
    transcripts_dir: Path,
    now: datetime | None = None,
) -> None:
    now = now or datetime.now(UTC)
    stamp = now.isoformat(timespec="seconds")
    as_of = read_dates(con).as_of.isoformat()
    passed = sum(r["passed"] for r in records)

    transcripts_dir.mkdir(parents=True, exist_ok=True)
    for old in transcripts_dir.glob("*.json"):
        old.unlink()  # a transcript set is always one run, never a mix
    for r in records:
        case, res = r["case"], r["result"]
        transcript = {
            "case": case["id"],
            "question": case["question"],
            "view": case["view"] or "National",
            "recorded_at": stamp,
            "model": model,
            "prompt_version": PROMPT_VERSION,
            "data_as_of": as_of,
            "passed": r["passed"],
            "problems": r["problems"],
            "served_by": res.get("served_by", []),
            **{k: res.get(k) for k in ("status", "answer", "tool_calls", "grounding")},
        }
        (transcripts_dir / f"{case['id']}.json").write_text(
            json.dumps(transcript, indent=2, ensure_ascii=False, default=str) + "\n",
            encoding="utf-8",
        )

    lines = [
        "# Ask-anything eval results",
        "",
        f"- Run: {stamp}",
        f"- Model: `{model}` · prompt `{PROMPT_VERSION}`",
        f"- Data as of {as_of} · store built {built_at(con)}",
        f"- Passed: **{passed} of {len(records)}**",
        "",
        "Recorded by `make evals` against the real model. Transcripts: `docs/transcripts/`.",
        "",
        "| Case | View | Answered by | Status | Tool calls | Grounding | Result |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in records:
        case, res = r["case"], r["result"]
        calls = (
            ", ".join(
                f"{c['name']}({json.dumps(c.get('args', {}), ensure_ascii=False)})"
                + (" ✗" if "error" in c else "")
                for c in res.get("tool_calls", [])
            )
            or "none"
        )
        g = res.get("grounding")
        grounding = (
            "n/a" if not g else ("ok" if g["ok"] else f"blocked: {', '.join(g['unmatched'])}")
        )
        verdict = "pass" if r["passed"] else "FAIL: " + "; ".join(r["problems"])
        lines.append(
            f"| {case['id']} | {case['view'] or 'National'} | "
            f"{', '.join(res.get('served_by') or []) or 'n/a'} | {res.get('status')} | "
            f"{_cell(calls)} | {_cell(grounding)} | {_cell(verdict)} |"
        )
    results_path.parent.mkdir(parents=True, exist_ok=True)
    results_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
