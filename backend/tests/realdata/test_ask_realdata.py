"""The West question on the real data, with a scripted model: a faithful answer is grounded in
explain_change's output; the same answer with one invented number is blocked."""

from app.auth.scope import resolve_scope
from app.llm.fake import FakeLLM
from app.services.ask_service import ask

QUESTION = "Why did fill rate drop in the West last week?"
CALL = [("explain_change", {"metric": "fill_rate_cases", "period": "last_week"})]
ANSWER = (
    "Case fill in West fell from 85.3% (15–21 June 2026) to 81.9% (22–28 June 2026), −3.4 pts, "
    "beyond the noise floor of 2.4 pts (2 × 1.19 pts over 77 complete weeks). No-stock "
    "cancellations went from 1 to 6 and account for −3.5 pts; fill on delivered and partial "
    "orders moved +0.1 pts. The 6 cancellations are spread with no clear concentration: 3 "
    "warehouses (WH01 3, WH02 2, WH04 1) and 6 routes, and no SKU appears on more than 2 of them."
)


def run(db, tmp_path, answer):
    west = resolve_scope(db, "West")
    return ask(db, QUESTION, view=west, llm=FakeLLM([CALL, answer]), data_dir=tmp_path)


def test_faithful_answer_is_grounded(db, tmp_path):
    r = run(db, tmp_path, ANSWER)
    assert r["status"] == "answered", r
    assert r["grounding"]["unmatched"] == [] and len(r["grounding"]["checked"]) >= 15


def test_one_invented_number_blocks_it(db, tmp_path):
    r = run(db, tmp_path, ANSWER.replace("account for −3.5 pts", "account for −2.9 pts"))
    assert r["status"] == "blocked" and "2.9" in r["answer"]
