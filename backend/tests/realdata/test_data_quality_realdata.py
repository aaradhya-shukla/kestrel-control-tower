"""Panel counts on the clean data, verified by hand (docs/data-findings.md).

Several are below the figures computed on raw tables because test outlets are excluded."""

import pytest

from app.services.data_quality import findings


@pytest.fixture(scope="module")
def panel(db):
    return {f["id"]: f for f in findings(db) if f["major"]}


@pytest.mark.parametrize(
    ("finding_id", "count", "out_of"),
    [
        ("F-01", 0, 501_116),
        ("F-02", 5_651, 76_649),  # raw: 5,671
        ("F-08", 2_493, 83_411),
        ("F-09", 8_233, 8_233),
        ("F-15", 40, 40),
        ("F-16", 16_051, 76_649),  # raw: 16,100
        ("F-17", 524, 17_736),
        ("F-21", 3_464, 13_686),
        ("F-37", 48_164, 501_116),  # raw: 49,204
        ("F-38", 34_934, 36_460),
        ("F-40", 1_121, 12_561),  # raw: 1,133
    ],
)
def test_major_finding_counts(panel, finding_id, count, out_of):
    assert (panel[finding_id]["count"], panel[finding_id]["out_of"]) == (count, out_of)


def test_partner_api_net_overstatement(panel):
    assert "₹18.45 cr overstated" in panel["F-09"]["summary"]  # raw: ₹18.79 cr


def test_duplicate_outlets_by_gst(db):
    dupes = {f["id"]: f for f in findings(db)}["KP-2211"]
    # OUT00018 and OUT90118, both deleted; OUT00001's only "duplicates" are the test outlets
    assert (dupes["count"], dupes["out_of"]) == (2, 721)
    assert "(2 deleted)" in dupes["summary"]
