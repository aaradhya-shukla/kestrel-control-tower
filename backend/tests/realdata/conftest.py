"""Real-data checks (D-27). They run only when a built store exists in DATA_DIR."""

import duckdb
import pytest

from app.core.config import get_settings
from pipeline.build import LIVE_NAME


def pytest_collection_modifyitems(items):
    for item in items:
        if "realdata" in str(item.path):
            item.add_marker(pytest.mark.realdata)


@pytest.fixture(scope="session")
def db():
    path = get_settings().data_dir / LIVE_NAME
    if not path.exists():
        pytest.skip(f"no built store at {path}; run `make build` to enable real-data checks")
    con = duckdb.connect(str(path), read_only=True)
    yield con
    con.close()
