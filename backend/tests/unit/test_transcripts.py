import json

from fastapi.testclient import TestClient

from app.core.config import REPO_ROOT
from app.main import app
from app.services.transcripts import NONE_YET, load_transcripts


def test_no_transcripts_is_said_plainly(tmp_path):
    assert load_transcripts(tmp_path) == {"recorded": False, "transcripts": [], "message": NONE_YET}
    assert load_transcripts(tmp_path / "missing")["recorded"] is False


def test_recorded_transcripts_are_returned_as_written(tmp_path):
    t = {"case": "q1", "question": "q", "model": "m", "recorded_at": "2026-12-05T00:00:00+00:00"}
    (tmp_path / "q1.json").write_text(json.dumps(t))
    (tmp_path / "broken.json").write_text("{not json")
    out = load_transcripts(tmp_path)
    assert out["recorded"] is True and out["transcripts"] == [t] and out["message"] is None


def test_route_reads_the_repo_transcripts():
    body = TestClient(app).get("/ask/transcripts").json()
    files = list((REPO_ROOT / "docs" / "transcripts").glob("*.json"))
    assert body["recorded"] is bool(files)
    if not files:
        assert body["message"].startswith("No transcripts have been recorded yet")
