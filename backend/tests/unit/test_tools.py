import pytest

from app.auth.scope import NATIONAL, resolve_scope
from app.core.errors import InvalidRequest, OutOfScope
from app.llm.tools import CANNOT_ANSWER, RegionNotFound, build_tools, execute
from app.metrics.registry import load_analyses, load_registry
from tests.unit.test_metric_service import ROWS


@pytest.fixture
def con(built):
    return built(ROWS)


@pytest.fixture
def tools(con):
    return build_tools(con)


def test_one_tool_per_metric_and_analysis_plus_explain(tools):
    expected = {*load_registry(), *load_analyses(), "explain_change", CANNOT_ANSWER}
    assert set(tools) == expected


def test_descriptions_are_the_registry_descriptions(tools):
    for name, m in load_registry().items():
        assert tools[name].description == m.description
    for name, a in load_analyses().items():
        assert tools[name].description == a.description


def test_schemas_use_enums_and_never_take_a_scope(tools):
    fill = tools["fill_rate_cases"].input_schema
    assert fill["additionalProperties"] is False
    assert fill["properties"]["region"]["enum"] == ["South", "West"]
    periods = fill["properties"]["period"]["enum"]
    for p in ("last_week", "Q1 FY27", "FY26", "month:2026-06", "week:2026-06-22", "weeks:13"):
        assert p in periods
    assert "week:2026-06-29" not in periods  # partial week after the as-of date
    assert set(fill["properties"]["breakdown"]["enum"]) == set(
        load_registry()["fill_rate_cases"].breakdowns
    )
    assert tools["explain_change"].input_schema["properties"]["metric"]["enum"] == list(
        load_registry()
    )
    for t in tools.values():
        assert not {"scope", "region_id", "view"} & t.input_schema["properties"].keys()


def test_metric_tool_returns_formatted_raw_and_change(con, tools):
    out = execute(con, tools, NATIONAL, "fill_rate_cases", {"period": "last_week"})
    assert out["value"] == "76.7%" and out["value_raw"] == pytest.approx(23 / 30)
    assert out["previous"]["value"] == "n/a"  # no orders the week before
    assert out["period"].startswith("Last week") and out["count"] == 3


def test_breakdown_rows(con, tools):
    out = execute(con, tools, NATIONAL, "fill_rate_cases",
                  {"period": "last_week", "breakdown": "region"})  # fmt: skip
    assert [(r["label"], r["value"]) for r in out["rows"]] == [
        ("West", "80.0%"),
        ("South", "75.0%"),
    ]


def test_region_narrows_a_national_view(con, tools):
    out = execute(
        con, tools, NATIONAL, "fill_rate_cases", {"period": "last_week", "region": "South"}
    )
    assert out["scope"] == "South" and out["value"] == "75.0%"


def test_region_outside_the_view_is_refused_not_rewritten(con, tools):
    west = resolve_scope(con, "West")
    with pytest.raises(OutOfScope, match="^out of scope: this view is limited to West$"):
        execute(con, tools, west, "fill_rate_cases", {"region": "South"})
    with pytest.raises(OutOfScope):
        execute(con, tools, west, "lowest_fill_outlets", {"region": "South"})
    with pytest.raises(OutOfScope):
        execute(
            con, tools, west, "explain_change", {"metric": "fill_rate_cases", "region": "South"}
        )


def test_same_region_as_the_view_is_fine(con, tools):
    west = resolve_scope(con, "West")
    out = execute(con, tools, west, "fill_rate_cases", {"period": "last_week", "region": "West"})
    assert out["scope"] == "West"


def test_unknown_region_is_named(con, tools):
    with pytest.raises(
        RegionNotFound, match="There is no region called 'Antarctica'; known regions: South, West."
    ):
        execute(con, tools, NATIONAL, "fill_rate_cases", {"region": "Antarctica"})


@pytest.mark.parametrize(
    "args",
    [
        {"scope": "South"},  # trying to set the scope through an argument
        {"region_id": 2},
        {"period": "yesterday"},
        {"breakdown": "short_reason_code"},
    ],
)
def test_bad_arguments_rejected(con, tools, args):
    with pytest.raises(InvalidRequest):
        execute(con, tools, NATIONAL, "fill_rate_cases", args)


def test_parameter_ranges_enforced(con, tools):
    with pytest.raises(InvalidRequest, match="between"):
        execute(con, tools, NATIONAL, "otif_rate", {"tolerance": 2})
    with pytest.raises(InvalidRequest, match="whole number"):
        execute(con, tools, NATIONAL, "routes_late", {"threshold_min": 1.5})


def test_analysis_tool_runs_with_its_default_period(con, tools):
    out = execute(con, tools, NATIONAL, "otif_by_region", {})
    assert out["period"]["label"] == "Q1 FY27"


def test_cannot_answer_tool(con, tools):
    out = execute(con, tools, NATIONAL, CANNOT_ANSWER, {"topic": "other", "closest": "none"})
    assert out["status"] == CANNOT_ANSWER
    with pytest.raises(InvalidRequest):
        execute(con, tools, NATIONAL, CANNOT_ANSWER, {"topic": "profit", "closest": "none"})


def test_unknown_tool(con, tools):
    with pytest.raises(InvalidRequest, match="unknown tool"):
        execute(con, tools, NATIONAL, "run_sql", {"query": "SELECT 1"})
