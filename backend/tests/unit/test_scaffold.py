from app.main import app
from pipeline.cli import main


def test_app_imports():
    assert app.title == "Kestrel Control Tower"


def test_freight_ingest_without_a_key_says_so(monkeypatch, capsys):
    monkeypatch.delenv("PARTNER_API_KEY", raising=False)
    assert main(["ingest", "freight"]) == 1
    assert capsys.readouterr().err == "kestrel: freight not loaded: PARTNER_API_KEY not set\n"
