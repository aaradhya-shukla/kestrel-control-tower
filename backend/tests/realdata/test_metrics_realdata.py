"""Section 7 real-data checks for the metric layer, run through metric_service.

Tolerance ±0.05 percentage points. If one fails, stop and report; never adjust a definition.
"""

import statistics

import pytest

from app.auth.scope import NATIONAL, resolve_scope
from app.core.db import read_dates
from app.core.periods import complete_weeks
from app.services.metric_service import compute_metric, compute_sensitivity

TOL = 0.05


def pct(row):
    return row.value * 100


def rate(rows, keys):
    picked = [r for r in rows if r.key in keys]
    return 100 * sum(r.numerator for r in picked) / sum(r.denominator for r in picked)


@pytest.fixture(scope="module")
def west(db):
    return resolve_scope(db, "West")


def test_national_fill_rate_cases(db):
    assert pct(compute_metric(db, "fill_rate_cases").total) == pytest.approx(84.53, abs=TOL)


def test_national_fill_rate_eaches(db):
    assert pct(compute_metric(db, "fill_rate_eaches").total) == pytest.approx(84.23, abs=TOL)


def test_case_fill_delivered_orders_only(db):
    # "delivered orders" = DELIVERED + PARTIAL (confirmed; DELIVERED alone is 85.87)
    rows = compute_metric(db, "fill_rate_cases", breakdown="order_status").rows
    assert rate(rows, {"DELIVERED", "PARTIAL"}) == pytest.approx(85.88, abs=TOL)


def test_naive_mixed_unit_sum_is_not_what_we_report(db):
    (naive,) = db.execute(
        "SELECT 100 * sum(l.delivered_qty) / sum(l.ordered_qty) FROM clean.order_lines l "
        "JOIN clean.orders o USING (order_id) WHERE o.order_status IN ('DELIVERED', 'PARTIAL')"
    ).fetchone()
    assert naive == pytest.approx(88.07, abs=TOL)
    rows = compute_metric(db, "fill_rate_cases", breakdown="order_status").rows
    assert abs(rate(rows, {"DELIVERED", "PARTIAL"}) - naive) > 2


def test_q1_fy26_and_q1_fy27_case_fill(db):
    assert pct(compute_metric(db, "fill_rate_cases", period="Q1 FY26").total) == pytest.approx(
        84.58, abs=TOL
    )
    assert pct(compute_metric(db, "fill_rate_cases", period="Q1 FY27").total) == pytest.approx(
        84.36, abs=TOL
    )


@pytest.mark.parametrize(
    ("period", "fill", "no_stock_cancels"),
    [("week:2026-06-15", 85.30, 1), ("last_week", 81.94, 6)],
)
def test_west_weeks(db, west, period, fill, no_stock_cancels):
    r = compute_metric(db, "fill_rate_cases", scope=west, period=period, breakdown="order_status")
    assert pct(r.total) == pytest.approx(fill, abs=TOL)
    cancelled = {row.key: row.count for row in r.rows}.get("CANCELLED", 0)
    assert cancelled == no_stock_cancels


def test_west_weekly_standard_deviation(db, west):
    dates = read_dates(db)
    weeks = complete_weeks(dates.data_start, dates.as_of)
    assert (len(weeks), weeks[0].isoformat(), weeks[-1].isoformat()) == (
        77,
        "2025-01-06",
        "2026-06-22",
    )
    rows = compute_metric(db, "fill_rate_cases", scope=west, breakdown="week").rows
    values = [pct(r) for r in rows if r.key in set(weeks)]
    assert len(values) == 77
    assert statistics.stdev(values) == pytest.approx(1.19, abs=TOL)
    assert statistics.pstdev(values) == pytest.approx(1.18, abs=TOL)


def test_excursions_per_100_chilled_all_time(db):
    assert compute_metric(db, "excursions_per_100_chilled").total.value == pytest.approx(
        3.12, abs=TOL
    )


def test_on_time_all_time(db):
    # 72.74% on the clean definition: test outlets excluded, dispatched on or before the as-of
    # date. The brief's ~72.8 was computed on raw deliveries including test outlets (72.75).
    r = compute_metric(db, "on_time_rate", scope=NATIONAL)
    assert pct(r.total) == pytest.approx(72.74, abs=TOL)


def test_as_of_and_data_start_derived_from_the_data(db):
    as_of, start, source = db.execute(
        "SELECT as_of, data_start, dates_source FROM build_info"
    ).fetchone()
    assert (as_of.isoformat(), start.isoformat()) == ("2026-06-30", "2025-01-01")
    assert source == "derived from order dates"


OTIF_TABLE = {0.80: 61.8, 0.85: 42.0, 0.90: 12.9, 0.95: 0.7}


def test_in_full_at_95_is_about_one_percent(db):
    # F-01: no order line is ever delivered in full, so strict in-full is near zero (0.957%)
    assert pct(compute_metric(db, "in_full_rate").total) == pytest.approx(0.96, abs=TOL)


def test_otif_sensitivity_table(db):
    table = {t: pct(row) for t, row in compute_sensitivity(db, "otif_rate")}
    assert table == pytest.approx(OTIF_TABLE, abs=TOL)


def test_sensitivity_route_returns_the_same_table(db):
    from fastapi.testclient import TestClient

    from app.main import app

    body = TestClient(app).get("/metrics/otif_rate/sensitivity").json()
    route = {row["tolerance"]: row["value"] * 100 for row in body["sensitivity"]}
    assert route == pytest.approx(OTIF_TABLE, abs=TOL)
    assert body["total"]["value"] * 100 == pytest.approx(route[0.95])  # headline = 95% row
