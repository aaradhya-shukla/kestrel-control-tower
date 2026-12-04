from app.main import app
from pipeline.cli import main


def test_app_imports():
    assert app.title == "Kestrel Control Tower"


def test_cli_commands_are_stubbed():
    assert main(["build"]) == 2
    assert main(["ingest", "freight"]) == 2
