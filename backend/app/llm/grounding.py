"""Grounding check (D-25): every number in an answer must come from the tool outputs.

A number in the answer passes if it is
  - a value the tools formatted, written as the tool wrote it ("81.9%" -> 81.9), or
  - a raw tool value rounded to the same or finer precision than the tool displayed it:
    with "2.4 pts" shown for 2.376, "2.4" and "2.38" pass and "2" fails.
Sign and minus characters, digit grouping (13,098 or 1,23,456) and fraction <-> percent
(0.8194 shown as "81.9%") are normalised. Exempt: dates and date ranges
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


def _shown(a: float, decimals: int) -> set[str]:
    """`a` as it could be written with `decimals` places: half-up, or as Python formats it
    (which is how the tools format their own values)."""
    step = Decimal(1).scaleb(-decimals)
    return {f"{a:.{decimals}f}", str(Decimal(repr(a)).quantize(step, rounding=ROUND_HALF_UP))}


@dataclass(frozen=True)
class Allowed:
    """Numbers the tools gave: formatted ones as written, raw ones with the precision the tools
    displayed them at (0 when no tool displayed them)."""

    formatted: frozenset[str]
    raw: tuple[tuple[float, int], ...]


def allowed_numbers(tool_outputs: list) -> Allowed:
    formatted: dict[str, tuple[float, int]] = {}
    raws: list[float] = []
    for item in _walk(tool_outputs):
        if isinstance(item, str):  # dates in tool strings do not license numbers either
            for _, value, decimals in _numbers(strip_exempt(item)):
                formatted[f"{value:.{decimals}f}"] = (value, decimals)
        else:
            raws.append(abs(float(item)))
    raw: list[tuple[float, int]] = []
    exponents = (0, 2, -2)  # the raw value, as a percent, as a fraction of a percent
    for r in raws:
        # the finest precision any tool displayed r at, per scale
        shown = {}
        for e in exponents:
            v = r * 10**e
            hits = [d for f, d in formatted.values() if f"{f:.{d}f}" in _shown(v, d)]
            if hits:
                shown[e] = max(hits)
        for e in exponents:
            # d decimals at scale 10^j are d + (j - e) decimals at scale 10^e: "81.9%" (1 dp as a
            # percent) asks for 3 dp as a fraction, so 0.819 passes and 0.82 does not
            need = max((d + j - e for j, d in shown.items()), default=0)
            raw.append((r * 10**e, max(need, 0)))
    return Allowed(frozenset(formatted), tuple(raw))


def _matches(value: float, decimals: int, allowed: Allowed) -> bool:
    written = f"{value:.{decimals}f}"
    if written in allowed.formatted:
        return True
    return any(decimals >= shown and written in _shown(v, decimals) for v, shown in allowed.raw)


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
