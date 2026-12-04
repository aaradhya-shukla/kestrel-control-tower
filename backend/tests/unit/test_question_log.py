from app.services.question_log import log_question, read_log


def test_appends_one_line_per_question(tmp_path):
    log_question(tmp_path, "what's our profit?", scope="National", reason="other", closest="none")
    log_question(tmp_path, "ROI on promos — ₹?", scope="West", reason="other")
    entries = read_log(tmp_path)
    assert [(e["question"], e["scope"], e["closest"]) for e in entries] == [
        ("what's our profit?", "National", "none"),
        ("ROI on promos — ₹?", "West", None),
    ]
    assert all(e["at"] for e in entries)
    assert (tmp_path / "question_log.jsonl").read_text(encoding="utf-8").count("\n") == 2


def test_empty_log(tmp_path):
    assert read_log(tmp_path) == []
