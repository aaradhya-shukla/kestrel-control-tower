"""Questions the registry cannot answer yet, one JSON object per line in
DATA_DIR/question_log.jsonl: the backlog of metrics people actually ask for."""

import json
from datetime import UTC, datetime
from pathlib import Path

LOG_NAME = "question_log.jsonl"


def log_question(
    data_dir: Path, question: str, *, scope: str, reason: str, closest: str | None = None
) -> dict:
    entry = {
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
        "question": question,
        "scope": scope,
        "reason": reason,
        "closest": closest,
    }
    data_dir.mkdir(parents=True, exist_ok=True)
    with (data_dir / LOG_NAME).open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def read_log(data_dir: Path) -> list[dict]:
    path = data_dir / LOG_NAME
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
