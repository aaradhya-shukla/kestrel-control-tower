"""Recorded ask-anything transcripts (docs/transcripts/*.json, written only by `make evals`)."""

import json
from pathlib import Path

NONE_YET = (
    "No transcripts have been recorded yet. They are written by `make evals`, which runs the "
    "sample questions against the real model and needs ANTHROPIC_API_KEY."
)


def load_transcripts(directory: Path) -> dict:
    items = []
    for path in sorted(directory.glob("*.json")) if directory.is_dir() else []:
        try:
            items.append(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue  # a damaged file is skipped, not repaired or guessed at
    return {
        "recorded": bool(items),
        "transcripts": items,
        "message": None if items else NONE_YET,
    }
