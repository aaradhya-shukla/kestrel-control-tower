import pytest

from app.llm.grounding import check, strip_exempt

TOOL = [
    {
        "label": "Fill rate (cases)",
        "scope": "West",
        "period": "Last week (22 Jun 2026 – 28 Jun 2026)",
        "value": "81.9%",
        "value_raw": 0.8194302,
        "count": 13098,
        "previous": {"period": "Week of 15 Jun 2026", "value": "85.3%", "value_raw": 0.8530477},
        "change": {"formatted": "−3.4 pts", "raw": -3.3637},
        "no_stock": {"before": 1, "now": 6},
        "noise_floor": {"value": 2.376, "formatted": "2.4 pts"},
        "overstated_inr": 184500000.0,
    }
]

# --- grounded answers pass ---


@pytest.mark.parametrize(
    "answer",
    [
        "Case fill in West fell from 85.3% to 81.9% (−3.4 pts).",
        "It dropped 3.4 points, from 85.3 to 81.9 percent.",  # sign and unit dropped
        "Fill was 81.94% last week.",  # more precision, still the tool's number
        "Fill was 0.819 as a fraction.",  # fraction <-> percent, as fine as the shown 81.9%
        "No-stock cancellations went from 1 to 6, beyond a floor of 2.4 pts.",
        "A floor of 2.38 pts.",  # the raw value, finer than shown
        "Across 13,098 orders.",  # digit grouping
        "Across 13098 orders.",
        "Order 13,098 of them.",
        "The change is -3.36 pts.",  # ASCII minus, two decimals of the raw change
    ],
)
def test_grounded_answers_pass(answer):
    g = check(answer, TOOL)
    assert g.ok, g.unmatched


# --- invented numbers are blocked ---


@pytest.mark.parametrize(
    ("answer", "bad"),
    [
        ("Case fill fell to 79.2% last week.", ["79.2"]),
        ("Fill fell 3.5 pts.", ["3.5"]),  # rounding the wrong way is not the tool's number
        ("Seven no-stock cancellations, up from 9.", ["9"]),
        ("That took 28 orders.", ["28"]),  # 28 appears only inside a tool's date string
        ("That is 12 orders short.", ["12"]),
        ("Fill was 81.8%.", ["81.8"]),
    ],
)
def test_invented_numbers_are_blocked(answer, bad):
    g = check(answer, TOOL)
    assert not g.ok
    assert g.unmatched == bad


def test_a_computed_difference_not_in_the_tools_is_blocked():
    # the tools give the change pre-computed; a model-made 3.36 + 1 is not grounded
    assert check("A gap of 4.36 pts.", TOOL).unmatched == ["4.36"]


# --- exemptions ---


@pytest.mark.parametrize(
    "text",
    [
        "22–28 June 2026",
        "22 Jun – 28 Jun 2026",
        "1 Apr – 30 Jun 2026",
        "week of 15 Jun",
        "June 22, 2026",
        "June 2026",
        "2026-06-30",
        "2026-06-22..2026-06-28",
        "Q1 FY27 vs Q1 FY26",
        "FY26",
        "week 26",
        "at 14:05",
        "in 2025",
    ],
)
def test_dates_and_period_labels_are_exempt(text):
    g = check(f"In {text} nothing else.", [])
    assert g.ok and g.checked == [], (text, g.checked)


@pytest.mark.parametrize("code", ["RT0052", "OUT00272", "F-16", "SKU00164", "WH01", "CR03"])
def test_identifiers_are_not_numbers(code):
    assert check(f"See {code}.", []).checked == []


def test_numbers_in_the_question_are_exempt():
    q = "Which routes are more than 2 hours late on more than 1 delivery in 10? Top 5 please."
    a = "Every route has more than 1 in 10 deliveries over 2 hours late; there is no top 5."
    assert check(a, [], question=q).ok


def test_question_exemption_does_not_cover_other_numbers():
    g = check("Top 5 outlets, worst at 41.5%.", [], question="top 5 outlets")
    assert g.unmatched == ["41.5"]


def test_numbers_inside_tool_strings_count():
    g = check("RT01 leads every category with 32.3%–36.7% of credit notes.",
              [{"message": "RT01 leads (32.3%–36.7% of credit notes)."}])  # fmt: skip
    assert g.ok


def test_strip_exempt_keeps_ordinary_numbers():
    assert "81.9" in strip_exempt("81.9% in the week of 22 Jun 2026")
    assert "22" not in strip_exempt("81.9% in the week of 22 Jun 2026")


@pytest.mark.parametrize(
    ("answer", "ok"),
    [
        ("A noise floor of 2.4 pts.", True),  # as the tool formatted it
        ("A noise floor of 2.38 pts.", True),  # raw 2.376 at finer precision
        ("A noise floor of 2.376 pts.", True),
        ("A noise floor of about 2 pts.", False),  # coarser than the tool showed
        ("Fill was 81.94%.", True),  # raw 0.8194302 finer than the shown 81.9%
        ("Fill was 81.9%.", True),
        ("Fill was 82%.", False),  # coarser than the shown 81.9%
        ("Down 3.36 pts.", True),  # raw change finer than the shown −3.4
        ("Down 3 pts.", False),
        ("A fraction of 0.82.", False),  # 82%, coarser than the shown 81.9%
    ],
)
def test_precision_must_be_at_least_what_the_tool_showed(answer, ok):
    assert check(answer, TOOL).ok is ok
