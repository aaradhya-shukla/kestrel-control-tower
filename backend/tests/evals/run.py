"""`make evals`: run the ask-anything evals against the real model.

Needs ANTHROPIC_API_KEY and a built store (make build). Writes docs/evals/results.md and
docs/transcripts/*.json. Exit code 0 if every case passed, 1 if any failed, 2 if it could not run.
"""

import sys

from app.core.config import REPO_ROOT, get_settings
from app.core.db import StoreNotReady, connect
from app.llm.anthropic_client import AnthropicClient
from tests.evals.cases import CASES
from tests.evals.harness import run_cases, write_outputs

RESULTS = REPO_ROOT / "docs" / "evals" / "results.md"
TRANSCRIPTS = REPO_ROOT / "docs" / "transcripts"


def main() -> int:
    settings = get_settings()
    if not settings.anthropic_api_key:
        print(
            "make evals: ANTHROPIC_API_KEY is not set. Add it to .env to run the evals against the "
            "real model; nothing was run and no results or transcripts were written.",
            file=sys.stderr,
        )
        return 2
    try:
        con = connect()
    except StoreNotReady as e:
        print(f"make evals: {e}", file=sys.stderr)
        return 2
    model = settings.anthropic_model
    try:
        records = run_cases(
            con,
            lambda: AnthropicClient(api_key=settings.anthropic_api_key, model=model),
            CASES,
            data_dir=settings.data_dir,
        )
        write_outputs(con, records, model=model, results_path=RESULTS, transcripts_dir=TRANSCRIPTS)
    finally:
        con.close()
    passed = sum(r["passed"] for r in records)
    print(
        f"{passed} of {len(records)} cases passed ({model}); see {RESULTS.relative_to(REPO_ROOT)}"
    )
    for r in records:
        if not r["passed"]:
            print(f"  FAIL {r['case']['id']}: {'; '.join(r['problems'])}")
    return 0 if passed == len(records) else 1


if __name__ == "__main__":
    sys.exit(main())
