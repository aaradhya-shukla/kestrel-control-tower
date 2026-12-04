from app.main import app
from pipeline.cli import main


def test_app_imports():
    assert app.title == "Kestrel Control Tower"


def test_freight_ingest_is_stubbed():
    assert main(["ingest", "freight"]) == 2
