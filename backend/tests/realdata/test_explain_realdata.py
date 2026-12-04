"""explain_change on West last week: the showcase question (D-24)."""

import pytest

from app.auth.scope import resolve_scope
from app.services.explain_service import explain_change


@pytest.fixture(scope="module")
def west_last_week(db):
    return explain_change(
        db, "fill_rate_cases", scope=resolve_scope(db, "West"), period="last_week"
    )


def test_change_beyond_the_noise_floor(west_last_week):
    r = west_last_week
    assert (r["before"]["formatted"], r["now"]["formatted"]) == ("85.3%", "81.9%")
    assert r["change"]["value"] == pytest.approx(-3.36, abs=0.05)
    assert r["noise_floor"]["value"] == pytest.approx(2 * 1.19, abs=0.05)
    assert r["noise_floor"]["weeks"] == 77
    assert r["meaningful"] is True


def test_no_stock_cancellations_drive_it_and_are_spread(west_last_week):
    r = west_last_week
    ns = r["no_stock_cancellations"]
    assert (ns["before"], ns["now"]) == (1, 6)
    assert [w["orders"] for w in ns["warehouses"]] == [3, 2, 1]  # 3 warehouses
    assert len(ns["routes"]) == 6 and ns["top_sku"]["orders"] <= 2
    assert ns["concentrated"] is False
    cancelled = r["drivers"]["order_status"][0]
    assert cancelled["label"] == "CANCELLED"
    assert cancelled["contribution_pts"] == pytest.approx(-3.50, abs=0.05)


def test_warehouses_and_routes_reported_as_spread(west_last_week):
    c = west_last_week["concentration"]
    assert c["warehouse"]["concentrated"] is False
    assert c["route"]["concentrated"] is False
    assert c["warehouse"]["text"].startswith("Spread across warehouses with no clear concentration")
