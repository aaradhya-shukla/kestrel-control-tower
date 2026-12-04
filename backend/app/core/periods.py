"""Reporting periods (D-18). Every period ends at the as-of date at the latest.

Accepted specs (case-insensitive):
  all_time · last_week · previous_week · week:YYYY-MM-DD (a Monday)
  weeks:N (the last N complete Monday–Sunday weeks, ending with last_week)
  last_month · month:YYYY-MM · last_quarter · Q1 FY27 (also q1_fy27, q1-fy27) · FY27
  YYYY-MM-DD..YYYY-MM-DD
The financial year runs April–March: FY27 = 1 Apr 2026 – 31 Mar 2027.

The as-of date and data start are not constants: the build derives them from the data and
records them in the store (see DataDates), and callers pass them in.
"""

import re
from dataclasses import dataclass
from datetime import date, timedelta

from app.core.errors import InvalidRequest


@dataclass(frozen=True)
class DataDates:
    """The window the store's data covers: periods never run outside it."""

    as_of: date
    data_start: date


class PeriodError(InvalidRequest):
    pass


@dataclass(frozen=True)
class Period:
    label: str
    start: date
    end: date

    @property
    def range_label(self) -> str:
        return f"{_d(self.start)} – {_d(self.end)}"

    def to_dict(self) -> dict:
        return {
            "label": self.label,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "range": self.range_label,
        }


def _d(d: date) -> str:
    return f"{d.day} {d:%b %Y}"


def _month_end(year: int, month: int) -> date:
    first_next = date(year + month // 12, month % 12 + 1, 1)
    return first_next - timedelta(days=1)


def fy_quarter(d: date) -> tuple[int, int]:
    """(quarter, two-digit FY) for a date: 2026-04-01 -> (1, 27)."""
    fy = d.year + 1 if d.month >= 4 else d.year
    return (d.month - 4) % 12 // 3 + 1, fy % 100


def _fy_quarter_bounds(q: int, fy: int) -> tuple[date, date]:
    start_month = (q - 1) * 3 + 4
    year = 2000 + fy - 1 + (start_month - 1) // 12
    month = (start_month - 1) % 12 + 1
    return date(year, month, 1), _month_end(year, month + 2)


def _week(monday: date, label: str | None = None) -> Period:
    return Period(label or f"Week of {_d(monday)}", monday, monday + timedelta(days=6))


def last_complete_week(as_of: date) -> Period:
    """The last complete Monday–Sunday week before the as-of date."""
    sunday = as_of - timedelta(days=as_of.weekday() + 1)
    return _week(sunday - timedelta(days=6))


def complete_weeks(start: date, end: date) -> list[date]:
    """Mondays of the Monday–Sunday weeks lying entirely inside [start, end]."""
    monday = start + timedelta(days=(7 - start.weekday()) % 7)
    weeks = []
    while monday + timedelta(days=6) <= end:
        weeks.append(monday)
        monday += timedelta(days=7)
    return weeks


def _named(spec: str, dates: DataDates) -> Period:
    as_of = dates.as_of
    if spec in ("all_time", "all"):
        return Period("All time", dates.data_start, as_of)
    if spec == "last_week":
        p = last_complete_week(as_of)
        return Period(f"Last week ({p.range_label})", p.start, p.end)
    if spec == "previous_week":
        p = last_complete_week(as_of)
        return _week(p.start - timedelta(days=7))
    if spec == "last_month":
        end = (
            as_of
            if as_of == _month_end(as_of.year, as_of.month)
            else as_of.replace(day=1) - timedelta(days=1)
        )
        return Period(f"{end:%B %Y}", end.replace(day=1), end)
    if spec == "last_quarter":
        q, fy = fy_quarter(as_of)
        start, end = _fy_quarter_bounds(q, fy)
        if end > as_of:
            q, fy = (q - 1, fy) if q > 1 else (4, fy - 1)
            start, end = _fy_quarter_bounds(q, fy)
        return Period(f"Q{q} FY{fy:02d}", start, end)
    raise PeriodError(f"unknown period {spec!r}")


def _parse(spec: str, dates: DataDates) -> Period:
    if m := re.fullmatch(r"weeks:(\d+)", spec):
        n = int(m[1])
        if not 1 <= n <= 104:
            raise PeriodError(f"weeks:N takes 1 to 104 weeks, got {n}")
        end = last_complete_week(dates.as_of).end
        start = end - timedelta(days=7 * n - 1)
        return Period(f"Last {n} weeks ({_d(start)} – {_d(end)})", start, end)
    if m := re.fullmatch(r"week:(\d{4}-\d{2}-\d{2})", spec):
        monday = date.fromisoformat(m[1])
        if monday.weekday() != 0:
            raise PeriodError(f"week must start on a Monday; {monday} is a {monday:%A}")
        return _week(monday)
    if m := re.fullmatch(r"month:(\d{4})-(\d{2})", spec):
        year, month = int(m[1]), int(m[2])
        start = date(year, month, 1)
        return Period(f"{start:%B %Y}", start, _month_end(year, month))
    if m := re.fullmatch(r"q([1-4])[\s_-]*fy(\d{2})", spec):
        q, fy = int(m[1]), int(m[2])
        start, end = _fy_quarter_bounds(q, fy)
        return Period(f"Q{q} FY{fy:02d}", start, end)
    if m := re.fullmatch(r"fy(\d{2})", spec):
        fy = int(m[1])
        return Period(f"FY{fy:02d}", date(2000 + fy - 1, 4, 1), date(2000 + fy, 3, 31))
    if m := re.fullmatch(r"(\d{4}-\d{2}-\d{2})\.\.(\d{4}-\d{2}-\d{2})", spec):
        start, end = date.fromisoformat(m[1]), date.fromisoformat(m[2])
        if end < start:
            raise PeriodError(f"period ends before it starts: {spec}")
        return Period(f"{_d(start)} – {_d(end)}", start, end)
    return _named(spec, dates)


def resolve_period(spec: str, dates: DataDates) -> Period:
    """Parse a period spec and clip it to the data: never past the as-of date, never before
    the data starts."""
    try:
        p = _parse(spec.strip().lower(), dates)
    except ValueError as e:
        raise PeriodError(str(e)) from None
    as_of, start = dates.as_of, dates.data_start
    if p.start > as_of:
        raise PeriodError(f"{p.label} starts after the as-of date ({_d(as_of)}); no data yet")
    if p.end < start:
        raise PeriodError(f"{p.label} ends before the data starts ({_d(start)})")
    if p.end > as_of:
        p = Period(f"{p.label} to date", p.start, as_of)
    if p.start < start:
        p = Period(p.label, start, p.end)
    return p


def previous_period(p: Period, dates: DataDates) -> Period:
    """The period just before `p`, of the same kind: the week before a Monday–Sunday week, the
    month before a calendar month, the FY quarter before an FY quarter, otherwise the same
    number of days immediately before. Clipped to the data start."""
    days = (p.end - p.start).days + 1
    q, fy = fy_quarter(p.start)
    if p.start.weekday() == 0 and days == 7:
        prev = _week(p.start - timedelta(days=7))
    elif (p.start, p.end) == _fy_quarter_bounds(q, fy):
        pq, pfy = (q - 1, fy) if q > 1 else (4, fy - 1)
        prev = Period(f"Q{pq} FY{pfy:02d}", *_fy_quarter_bounds(pq, pfy))
    elif p.start.day == 1 and p.end == _month_end(p.start.year, p.start.month):
        end = p.start - timedelta(days=1)
        prev = Period(f"{end:%B %Y}", end.replace(day=1), end)
    else:
        end = p.start - timedelta(days=1)
        start = end - timedelta(days=days - 1)
        prev = Period(f"{_d(start)} – {_d(end)}", start, end)
    if prev.end < dates.data_start:
        raise PeriodError(f"there is no period before {p.label} in the data")
    if prev.start < dates.data_start:
        prev = Period(f"{prev.label} (from {_d(dates.data_start)})", dates.data_start, prev.end)
    return prev
