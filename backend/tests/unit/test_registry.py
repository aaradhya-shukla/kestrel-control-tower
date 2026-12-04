from app.metrics.registry import DIMENSIONS, load_registry

EXPECTED = {
    "fill_rate_cases",
    "fill_rate_eaches",
    "on_time_rate",
    "in_full_rate",
    "otif_rate",
    "excursions_per_100_chilled",
}


def test_registry_loads_every_metric_with_a_template():
    reg = load_registry()
    assert set(reg) == EXPECTED
    for m in reg.values():
        assert m.sql.lstrip().startswith("--")  # each template states its definition
        assert m.description and m.owner
        assert set(m.breakdowns) <= DIMENSIONS.keys()


def test_headline_is_case_fill():
    assert [m.name for m in load_registry().values() if m.headline] == ["fill_rate_cases"]


def test_otif_sensitivity_and_defaults():
    otif = load_registry()["otif_rate"]
    assert otif.sensitivity == {"param": "tolerance", "values": [0.80, 0.85, 0.90, 0.95]}
    assert otif.params["tolerance"].default == 0.95
    assert otif.params["on_time_minutes"].default == 60


def test_category_only_for_line_grain_metrics():
    reg = load_registry()
    with_category = {n for n, m in reg.items() if "category" in m.breakdowns}
    assert with_category == {"fill_rate_cases", "fill_rate_eaches"}


def test_only_excursions_is_indicative_with_its_findings():
    reg = load_registry()
    assert {n for n, m in reg.items() if m.caveat} == {"excursions_per_100_chilled"}
    caveat = reg["excursions_per_100_chilled"].caveat
    assert caveat["findings"] == ["F-16", "F-17"]
    assert caveat["text"].startswith("Indicative.")
    assert "Indicative only" in reg["excursions_per_100_chilled"].description  # the LLM sees it
