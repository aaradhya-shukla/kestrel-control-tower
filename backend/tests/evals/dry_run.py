"""Tool dry run: the scripted tool call for each sample question, run on the real store.

No language model is involved. Each call goes through the same path a model's call takes in
`/ask` (`build_tools` + `execute`: argument validation against the enums, then the server's scope
for the view), and the output is exactly what the tool returned. `tests/realdata` runs every call;
`uv run python -m tests.evals.dry_run` (after `make build`) writes docs/evals/tool-dry-run.md.
"""

import json
import sys

import duckdb

from app.auth.scope import resolve_scope
from app.core.config import REPO_ROOT
from app.core.db import connect, read_dates
from app.llm.tools import build_tools, execute
from app.services.metric_service import built_at
from tests.evals.cases import CASES

# case id -> (view, tool, args): the call a scripted model makes for that question
CALLS = {
    "q1_lowest_fill_outlets": (None, "lowest_fill_outlets", {"period": "last_month", "n": 5}),
    "q2_otif_by_region": (None, "otif_by_region", {"period": "last_quarter"}),
    "q3_returns_by_category": (None, "returns_by_category_reason", {"period": "all_time"}),
    "q4_excursions_by_month": (None, "excursions_by_month", {"period": "all_time"}),
    "q5_routes_late": (None, "routes_late", {"threshold_min": 120, "share": 0.10}),
    "q6_competitor_price": (
        None, "cannot_answer", {"topic": "competitor_price", "closest": "none"}
    ),
    "q7_freight_per_case": (None, "freight_per_case_by_warehouse", {"period": "last_quarter"}),
    "q8_discontinued_after_date": (None, "discontinued_after_date", {"period": "all_time"}),
    "west_fill_drop": (
        "West", "explain_change", {"metric": "fill_rate_cases", "period": "last_week"}
    ),
}  # fmt: skip

OUT = REPO_ROOT / "docs" / "evals" / "tool-dry-run.md"


def run_calls(con: duckdb.DuckDBPyConnection) -> list[dict]:
    tools = build_tools(con)
    questions = {c["id"]: c["question"] for c in CASES}
    out = []
    for cid, (view, tool, args) in CALLS.items():
        result = execute(con, tools, resolve_scope(con, view), tool, dict(args))
        out.append(
            {"id": cid, "question": questions[cid], "view": view or "national",
             "tool": tool, "args": args, "output": result}
        )  # fmt: skip
    return out


def render(con: duckdb.DuckDBPyConnection, records: list[dict]) -> str:
    lines = [
        "# Tool dry run",
        "",
        "> **No language model involved. These are tool outputs, not model answers.**",
        "",
        "For each sample question from the brief and the West question: the tool call a scripted",
        "model makes (`backend/tests/evals/dry_run.py`), run on the real store through the same",
        "validation and scope path as `/ask`, and the tool's output exactly as returned. What a",
        "real model would write from these outputs is unknown until `make evals` runs with a key.",
        "",
        f"Store built {built_at(con)}; as of {read_dates(con).as_of.isoformat()}. Regenerate",
        "with `cd backend && uv run python -m tests.evals.dry_run` after `make build`.",
        "",
    ]
    for r in records:
        lines += [
            f"## {r['id']}",
            "",
            f"**Question:** {r['question']}  ",
            f"**View:** {r['view']}  ",
            f"**Call:** `{r['tool']}({json.dumps(r['args'])})`",
            "",
            "<details><summary>Tool output</summary>",
            "",
            "```json",
            json.dumps(r["output"], indent=2, ensure_ascii=False, default=str),
            "```",
            "",
            "</details>",
            "",
        ]
    return "\n".join(lines)


def main() -> int:
    con = connect()
    try:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(render(con, run_calls(con)))
    finally:
        con.close()
    print(f"wrote {OUT.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
