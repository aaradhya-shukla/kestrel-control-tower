from datetime import date

import pytest

from app.core.periods import (
    DataDates,
    PeriodError,
    complete_weeks,
    fy_quarter,
    last_complete_week,
    resolve_period,
)


def span(spec):
    p = resolve_period(spec, DATES)
    return p.start, p.end


DATES = DataDates(as_of=date(2026, 6, 30), data_start=date(2025, 1, 1))
AS_OF = DATES.as_of


def test_periods_follow_the_dates_passed_in():
    later = DataDates(as_of=date(2026, 9, 30), data_start=date(2025, 1, 1))
    assert resolve_period("last_quarter", later).label == "Q2 FY27"
    assert resolve_period("last_week", later).start == date(2026, 9, 21)


def test_last_week_is_last_complete_monday_to_sunday_before_as_of():
    assert span("last_week") == (date(2026, 6, 22), date(2026, 6, 28))
    assert span("previous_week") == (date(2026, 6, 15), date(2026, 6, 21))


def test_last_complete_week_when_as_of_is_a_sunday():
    p = last_complete_week(date(2026, 6, 28))
    assert (p.start, p.end) == (date(2026, 6, 15), date(2026, 6, 21))


@pytest.mark.parametrize(
    ("spec", "expected", "label"),
    [
        ("Q1 FY27", (date(2026, 4, 1), date(2026, 6, 30)), "Q1 FY27"),
        ("q1_fy26", (date(2025, 4, 1), date(2025, 6, 30)), "Q1 FY26"),
        ("Q4 FY25", (date(2025, 1, 1), date(2025, 3, 31)), "Q4 FY25"),
        ("Q3-FY26", (date(2025, 10, 1), date(2025, 12, 31)), "Q3 FY26"),
        ("last_quarter", (date(2026, 4, 1), date(2026, 6, 30)), "Q1 FY27"),
        ("last_month", (date(2026, 6, 1), date(2026, 6, 30)), "June 2026"),
        ("month:2026-02", (date(2026, 2, 1), date(2026, 2, 28)), "February 2026"),
        ("week:2026-06-15", (date(2026, 6, 15), date(2026, 6, 21)), "Week of 15 Jun 2026"),
        ("FY26", (date(2025, 4, 1), date(2026, 3, 31)), "FY26"),
        ("all_time", (date(2025, 1, 1), date(2026, 6, 30)), "All time"),
        (
            "2026-06-01..2026-06-14",
            (date(2026, 6, 1), date(2026, 6, 14)),
            "1 Jun 2026 – 14 Jun 2026",
        ),
    ],
)
def test_period_specs(spec, expected, label):
    p = resolve_period(spec, DATES)
    assert (p.start, p.end) == expected
    assert p.label == label


def test_periods_clip_at_as_of_and_data_start():
    p = resolve_period("FY27", DATES)
    assert (p.start, p.end, p.label) == (date(2026, 4, 1), AS_OF, "FY27 to date")
    assert span("FY25") == (date(2025, 1, 1), date(2025, 3, 31))


@pytest.mark.parametrize(
    "spec",
    ["Q2 FY27", "FY24", "week:2026-06-16", "month:2026-13", "yesterday", "2026-06-10..2026-06-01"],
)
def test_bad_periods_rejected(spec):
    with pytest.raises(PeriodError):
        resolve_period(spec, DATES)


def test_fy_quarter():
    assert fy_quarter(date(2026, 4, 1)) == (1, 27)
    assert fy_quarter(date(2026, 3, 31)) == (4, 26)
    assert fy_quarter(date(2025, 12, 31)) == (3, 26)


def test_complete_weeks_drop_partial_edges():
    weeks = complete_weeks(date(2025, 1, 1), AS_OF)
    assert weeks[0] == date(2025, 1, 6)
    assert weeks[-1] == date(2026, 6, 22)
    assert len(weeks) == 77


def test_last_week_label_shows_dates():
    assert resolve_period("last_week", DATES).label == "Last week (22 Jun 2026 – 28 Jun 2026)"


def test_last_n_complete_weeks():
    p = resolve_period("weeks:13", DATES)
    assert (p.start, p.end) == (date(2026, 3, 30), date(2026, 6, 28))
    assert p.start.weekday() == 0 and (p.end - p.start).days + 1 == 13 * 7
    assert p.label == "Last 13 weeks (30 Mar 2026 – 28 Jun 2026)"
    with pytest.raises(PeriodError):
        resolve_period("weeks:0", DATES)


@pytest.mark.parametrize(
    ("spec", "expected", "label"),
    [
        ("last_week", (date(2026, 6, 15), date(2026, 6, 21)), "Week of 15 Jun 2026"),
        ("last_month", (date(2026, 5, 1), date(2026, 5, 31)), "May 2026"),
        ("Q1 FY27", (date(2026, 1, 1), date(2026, 3, 31)), "Q4 FY26"),
        ("month:2026-04", (date(2026, 3, 1), date(2026, 3, 31)), "March 2026"),
        (
            "2026-06-01..2026-06-10",
            (date(2026, 5, 22), date(2026, 5, 31)),
            "22 May 2026 – 31 May 2026",
        ),
    ],
)
def test_previous_period(spec, expected, label):
    from app.core.periods import previous_period

    prev = previous_period(resolve_period(spec, DATES), DATES)
    assert (prev.start, prev.end, prev.label) == (*expected, label)


def test_no_previous_period_before_the_data():
    from app.core.periods import previous_period

    with pytest.raises(PeriodError, match="no period before"):
        previous_period(resolve_period("all_time", DATES), DATES)
