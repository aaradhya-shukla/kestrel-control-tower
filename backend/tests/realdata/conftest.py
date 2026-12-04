"""Real-data checks (D-27). They run only when a built store exists in DATA_DIR."""

import duckdb
import pytest

from app.core.db import StoreNotReady, store_path


def pytest_collection_modifyitems(items):
    for item in items:
        if "realdata" in str(item.path):
            item.add_marker(pytest.mark.realdata)


@pytest.fixture(scope="session")
def db():
    try:
        path = store_path()
    except StoreNotReady as e:
        pytest.skip(f"{e}; real-data checks need a built store")
    con = duckdb.connect(str(path), read_only=True)
    yield con
    con.close()
