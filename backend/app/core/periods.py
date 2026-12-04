"""Reporting periods (D-18). Every period ends at the as-of date at the latest.

Accepted specs (case-insensitive):
  all_time · last_week · previous_week · week:YYYY-MM-DD (a Monday)
  last_month · month:YYYY-MM · last_quarter · Q1 FY27 (also q1_fy27, q1-fy27) · FY27
  YYYY-MM-DD..YYYY-MM-DD
The financial year runs April–March: FY27 = 1 Apr 2026 – 31 Mar 2027.
"""

import re
from dataclasses import dataclass
from datetime import date, timedelta

from app.core.errors import InvalidRequest

AS_OF = date(2026, 6, 30)
DATA_START = date(2025, 1, 1)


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


def last_complete_week(as_of: date = AS_OF) -> Period:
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


def _named(spec: str) -> Period:
    if spec in ("all_time", "all"):
        return Period("All time", DATA_START, AS_OF)
    if spec == "last_week":
        p = last_complete_week()
        return Period(f"Last week ({p.range_label})", p.start, p.end)
    if spec == "previous_week":
        p = last_complete_week()
        return _week(p.start - timedelta(days=7))
    if spec == "last_month":
        end = (
            AS_OF
            if AS_OF == _month_end(AS_OF.year, AS_OF.month)
            else AS_OF.replace(day=1) - timedelta(days=1)
        )
        return Period(f"{end:%B %Y}", end.replace(day=1), end)
    if spec == "last_quarter":
        q, fy = fy_quarter(AS_OF)
        start, end = _fy_quarter_bounds(q, fy)
        if end > AS_OF:
            q, fy = (q - 1, fy) if q > 1 else (4, fy - 1)
            start, end = _fy_quarter_bounds(q, fy)
        return Period(f"Q{q} FY{fy:02d}", start, end)
    raise PeriodError(f"unknown period {spec!r}")


def _parse(spec: str) -> Period:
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
    return _named(spec)


def resolve_period(spec: str) -> Period:
    """Parse a period spec and clip it to the data: never past AS_OF, never before DATA_START."""
    try:
        p = _parse(spec.strip().lower())
    except ValueError as e:
        raise PeriodError(str(e)) from None
    if p.start > AS_OF:
        raise PeriodError(f"{p.label} starts after the as-of date ({_d(AS_OF)}); no data yet")
    if p.end < DATA_START:
        raise PeriodError(f"{p.label} ends before the data starts ({_d(DATA_START)})")
    if p.end > AS_OF:
        p = Period(f"{p.label} to date", p.start, AS_OF)
    if p.start < DATA_START:
        p = Period(p.label, DATA_START, p.end)
    return p
