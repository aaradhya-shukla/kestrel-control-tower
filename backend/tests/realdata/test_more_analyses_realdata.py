"""Real-data pins for the governed analyses behind sample questions Q2, Q3, Q4, Q5 and Q8."""

import pytest

from app.auth.scope import resolve_scope
from app.services.analysis_service import run_analysis


def test_q2_otif_by_region_last_complete_quarter(db):
    r = run_analysis(db, "otif_by_region")
    assert r["period"]["label"] == "Q1 FY27"
    rows = {x["label"]: x for x in r["rows"]}
    assert {k: v["formatted"] for k, v in rows.items()} == {
        "West": "0.7%", "South": "0.7%", "North": "1.0%", "East": "0.6%", "Central": "0.9%",
    }  # fmt: skip
    assert {k: v["sensitivity"]["0.80"] for k, v in rows.items()} == {
        "West": "60.3%", "South": "61.7%", "North": "63.2%", "East": "61.8%", "Central": "63.0%",
    }  # fmt: skip
    assert sum(v["count"] for v in rows.values()) == 13098  # Q1 FY27 orders


def test_q3_returns_by_category_reason(db):
    r = run_analysis(db, "returns_by_category_reason")
    top = r["rows"][0]
    assert (top["category"], top["notes"], top["leading_reason"]) == (
        "Dairy",
        1903,
        "RT01_NEAR_EXPIRY",
    )
    assert top["leading_share_formatted"] == "34.4%"
    assert r["message"] == (
        "RT01_NEAR_EXPIRY is the leading reason in every category (32.3%–36.7% of credit notes)."
    )
    assert r["total_notes"] == 13306  # 13,686 clean credit notes less 380 dated after the as-of
    assert r["caveat"]["findings"] == ["F-21", "F-40"]


def test_q4_excursions_by_month(db):
    r = run_analysis(db, "excursions_by_month")
    assert len(r["rows"]) == 18 and r["rows"][0]["key"] == "2025-01"
    assert r["total"]["formatted"] == "3.12"
    assert r["caveat"]["findings"] == ["F-16", "F-17"]


def test_q5_every_route_breaches(db):
    r = run_analysis(db, "routes_late")
    assert r["every_route_breaches"] is True and r["rows"] == []
    assert (r["routes_compared"], r["share_range"]["formatted"]) == (140, "20.3%–31.3%")
    assert r["overall"]["share_formatted"] == "25.3%"
    west = run_analysis(db, "routes_late", scope=resolve_scope(db, "West"))
    assert west["every_route_breaches"] and west["routes_compared"] == 83


def test_q8_discontinued_after_date(db):
    r = run_analysis(db, "discontinued_after_date")
    assert (r["outlets"], r["outlets_ordering"], r["lines"], r["skus"]) == (721, 721, 14095, 24)
    assert r["delivered_lines"] == 12555 and r["max_days_after"] == 374
    assert r["message"].startswith("Nearly every outlet")


@pytest.mark.parametrize("name", ["otif_by_region", "routes_late", "returns_by_category_reason"])
def test_regional_views_add_up_to_national(db, name):
    """A sanity check on scope injection: each region's counts sum to the national count."""
    key = {"otif_by_region": "count", "routes_late": None, "returns_by_category_reason": None}[name]
    national = run_analysis(db, name)
    regional = [run_analysis(db, name, scope=resolve_scope(db, r)) for r in
                ("West", "South", "North", "East", "Central")]  # fmt: skip
    if name == "routes_late":
        assert (
            sum(x["overall"]["deliveries"] for x in regional) == national["overall"]["deliveries"]
        )
    elif name == "returns_by_category_reason":
        assert sum(x["total_notes"] for x in regional) == national["total_notes"]
    else:
        assert sum(x[key] for x in national["rows"]) == national["total"]["count"]
