"""Request dependencies: a fresh read-only connection and the server-resolved scope."""

from typing import Annotated

import duckdb
from fastapi import Depends, Query

from app.auth.scope import Scope, resolve_scope
from app.core.db import get_con

Con = Annotated[duckdb.DuckDBPyConnection, Depends(get_con)]


def get_scope(
    con: Con,
    region: Annotated[
        str | None, Query(description="View scope: region name, code or id. Omit for national.")
    ] = None,
) -> Scope:
    return resolve_scope(con, region)


ScopeDep = Annotated[Scope, Depends(get_scope)]
