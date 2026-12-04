"""Region scope (D-28). The server resolves the scope and injects it into every query; callers
(including the LLM) never choose it. A request for data outside the scope is refused with
OutOfScope, never silently answered with the scoped region's numbers.

Region and outlet filters must lie inside the scope: an order's region is its outlet's region.
Warehouse and route filters are allowed from any region: every warehouse serves every region in
this data, so they narrow the scoped region's orders rather than leave it.
"""

from dataclasses import dataclass

import duckdb

from app.core.errors import InvalidRequest, OutOfScope


@dataclass(frozen=True)
class Scope:
    region_id: int | None = None
    region_name: str | None = None

    @property
    def label(self) -> str:
        return self.region_name or "National"

    def to_dict(self) -> dict:
        return {"region_id": self.region_id, "label": self.label}


NATIONAL = Scope()


def find_region(con: duckdb.DuckDBPyConnection, value: str | int) -> tuple[int, str]:
    """Match a region by id, code or name (case-insensitive) against the regions table."""
    row = con.execute(
        "SELECT region_id, region_name FROM clean.regions "
        "WHERE CAST(region_id AS VARCHAR) = $v OR lower(region_code) = lower($v) "
        "OR lower(region_name) = lower($v)",
        {"v": str(value).strip()},
    ).fetchone()
    if row is None:
        known = [
            r for (r,) in con.execute("SELECT region_name FROM clean.regions ORDER BY 1").fetchall()
        ]
        raise InvalidRequest(f"unknown region {value!r}; known regions: {', '.join(known)}")
    return row


def resolve_scope(con: duckdb.DuckDBPyConnection, region: str | int | None) -> Scope:
    if region is None or str(region).strip() == "":
        return NATIONAL
    return Scope(*find_region(con, region))


def refuse(scope: Scope) -> OutOfScope:
    return OutOfScope(f"out of scope: this view is limited to {scope.label}")


def enforce(con: duckdb.DuckDBPyConnection, scope: Scope, filters: dict[str, object]) -> None:
    """Raise OutOfScope if resolved filters reach outside the scope's region."""
    if scope.region_id is None:
        return
    if "region" in filters and filters["region"] != scope.region_id:
        raise refuse(scope)
    if "outlet" in filters:
        (outlet_region,) = con.execute(
            "SELECT region_id FROM clean.outlets WHERE outlet_id = ?", [filters["outlet"]]
        ).fetchone()
        if outlet_region != scope.region_id:
            raise refuse(scope)
