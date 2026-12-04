"""Grounding check (D-25): every number in an answer must come from the tool outputs.

Each number in the answer must equal a number in the tool results after normalisation:
fraction <-> percent, rounding to the precision shown in the answer, sign and minus-character
differences, and digit grouping (13,098 or 1,23,456). Exempt: dates and date ranges
("22–28 June 2026", "2026-06-30"), period labels ("Q1 FY27", "FY26", "week 26"), years, times,
and any number that appears in the user's question (thresholds, top-N counts). Codes such as
RT0052, OUT00272, F-16 or SKU00164 are identifiers, not numbers.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

_MINUS = str.maketrans({"−": "-", "–": "-", "—": "-"})
_MONTH = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|"
    r"Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?"
)
_EXEMPT = [
    # ISO dates and ranges: 2026-06-30, 2026-06-22..2026-06-28
    r"\d{4}-\d{2}-\d{2}(?:\s*(?:\.\.|[-–—]|to)\s*\d{4}-\d{2}-\d{2})?",
    # 22–28 June 2026 · 22 Jun – 28 Jun 2026 · 15 Jun · 1 Apr – 30 Jun 2026
    rf"\b\d{{1,2}}(?:\s+{_MONTH})?(?:\s*(?:[-–—]|to)\s*\d{{1,2}})?\s+{_MONTH}(?:,?\s+\d{{4}})?",
    # June 2026 (before "June 22", so the year is not read as a day)
    rf"\b{_MONTH}\s+\d{{4}}\b",
    # June 22, 2026 · Jun 22
    rf"\b{_MONTH}\s+\d{{1,2}}(?!\d)(?:st|nd|rd|th)?(?:,?\s+\d{{4}})?",
    # Q1 FY27 · FY26 · Q1 · week 26 · weeks 13
    r"\bQ[1-4](?:\s*FY\s*\d{2,4})?\b",
    r"\bFY\s*\d{2,4}\b",
    r"\bweeks?\s+\d{1,2}\b",
    # times and bare years
    r"\b\d{1,2}:\d{2}\b",
    r"\b(?:19|20)\d{2}\b",
]
_EXEMPT_RE = re.compile("|".join(f"(?:{p})" for p in _EXEMPT), re.IGNORECASE)
# a number not glued to letters, digits, '.', '-' on its left (so RT0052, F-16, SKU1 are skipped)
_NUMBER_RE = re.compile(r"(?<![\w.\-−–])([-−–]?\d+(?:,\d+)*(?:\.\d+)?)(?![\w])")


@dataclass
class Grounding:
    ok: bool
    checked: list[str] = field(default_factory=list)
    unmatched: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"ok": self.ok, "checked": self.checked, "unmatched": self.unmatched}


def _numbers(text: str) -> list[tuple[str, float, int]]:
    """(as written, absolute value, decimals shown) for each number in `text`."""
    out = []
    for m in _NUMBER_RE.finditer(text):
        raw = m.group(1)
        digits = raw.translate(_MINUS).lstrip("-").replace(",", "")
        decimals = len(digits.split(".")[1]) if "." in digits else 0
        out.append((raw, float(digits), decimals))
    return out


def strip_exempt(text: str) -> str:
    return _EXEMPT_RE.sub(" ", text)


def _walk(obj) -> Iterable[float | str]:
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, int | float):
        yield obj
    elif isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _walk(k)
            yield from _walk(v)
    elif isinstance(obj, list | tuple):
        for v in obj:
            yield from _walk(v)


def allowed_numbers(tool_outputs: list) -> set[float]:
    """Every number in the tool outputs, as fraction and as percent, unsigned."""
    allowed: set[float] = set()
    for item in _walk(tool_outputs):
        if isinstance(item, str):  # dates in tool strings do not license numbers either
            values = [v for _, v, _ in _numbers(strip_exempt(item))]
        else:
            values = [abs(float(item))]
        for v in values:
            allowed |= {v, v * 100, v / 100}
    return allowed


def _shown(a: float, decimals: int) -> set[str]:
    """`a` as it could be written with `decimals` places: half-up, or as Python formats it
    (which is how the tools format their own values)."""
    step = Decimal(1).scaleb(-decimals)
    return {f"{a:.{decimals}f}", str(Decimal(repr(a)).quantize(step, rounding=ROUND_HALF_UP))}


def _matches(value: float, decimals: int, allowed: set[float]) -> bool:
    """True if some allowed number, rounded to the precision shown, is the number shown."""
    written = f"{value:.{decimals}f}"
    return any(written in _shown(a, decimals) for a in allowed)


def check(answer: str, tool_outputs: list, question: str = "") -> Grounding:
    allowed = allowed_numbers(tool_outputs)
    asked = {v for _, v, _ in _numbers(strip_exempt(question))} | {
        v for _, v, _ in _numbers(question)
    }
    checked, unmatched = [], []
    for raw, value, decimals in _numbers(strip_exempt(answer)):
        checked.append(raw)
        if value in asked:
            continue
        if not _matches(value, decimals, allowed):
            unmatched.append(raw)
    return Grounding(ok=not unmatched, checked=checked, unmatched=unmatched)
