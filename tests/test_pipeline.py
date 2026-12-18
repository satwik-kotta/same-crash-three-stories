import pandas as pd
import pytest

from sgo import pipeline as p


# ------------------------------------------------------------ unit tests
def test_norm_ignores_formatting():
    assert p.norm("9:04") == p.norm("09:04")
    assert p.norm("7") == p.norm("7.0")
    assert p.norm("  Heavy   Truck ") == p.norm("heavy truck")
    assert p.norm(float("nan")) == ""


@pytest.mark.parametrize(
    "values, expected",
    [
        (["Minor", "Minor"], "same"),
        (["Minor", "Serious"], "conflict"),
        (["Minor", "Unknown"], "gap"),
        (["Yes", "[REDACTED, MAY CONTAIN CONFIDENTIAL BUSINESS INFORMATION]"], "gap"),
        ([7.0, float("nan")], "gap"),
        (["Other, see Narrative", "Heavy Truck"], "gap"),
    ],
)
def test_compare_values(values, expected):
    assert p.compare_values(values) == expected


def test_narrative_kind():
    assert p.narrative_kind("[REDACTED, MAY CONTAIN CONFIDENTIAL BUSINESS INFORMATION]") == "hidden"
    assert p.narrative_kind(None) == "hidden"
    assert p.narrative_kind("See Waymo report 123 for Narrative details.") == "pointer"
    long = "The vehicle was stopped at a red light when another car made contact with the rear bumper at low speed."
    assert p.narrative_kind(long) == "describes"


def test_latest_keeps_newest_version():
    df = pd.DataFrame({"Report ID": ["a", "a", "b"], "Report Version": [1, 2, 1], "x": [0, 1, 2]})
    out = p.latest(df).set_index("Report ID")
    assert out.loc["a", "x"] == 1 and len(out) == 2


def test_linked_groups_drop_blank_ids():
    df = pd.DataFrame(
        {
            "Same Incident ID": ["k", "k", " ", " ", "solo"],
            "Reporting Entity": ["A", "B", "C", "D", "E"],
            "Narrative": [""] * 5,
        }
    )
    g = p.linked_groups(df)
    assert set(g["sid"]) == {"k"} and g["parties"].iloc[0] == "A + B"


# ------------------------------------------------------------ data tests
@pytest.fixture(scope="module")
def archive():
    return p.load("2021-2025")


def test_checksum_guard(tmp_path, monkeypatch):
    bad = tmp_path / "x.csv"
    bad.write_text("Report Type\n1-Day\n")
    monkeypatch.setitem(p.ERAS, "2021-2025", bad)
    with pytest.raises(ValueError):
        p.load("2021-2025")


def test_one_row_per_report(archive):
    rep = p.latest(archive)
    assert rep["Report ID"].is_unique
    assert len(rep) == 1899


def test_every_linked_crash_has_two_reports(archive):
    g = p.linked_groups(p.latest(archive))
    sizes = g.groupby("sid").size()
    assert sizes.min() >= 2
    assert len(sizes) == 363 and len(g) == 742


def test_structured_fields_rarely_conflict(archive):
    t = p.field_agreement(p.linked_groups(p.latest(archive)))
    assert t["conflict_pct"].max() < 2.0
    odd = t.set_index("field").loc["Within ODD?"]
    assert odd["gap_pct"] > 40


def test_cruise_gm_pairs_have_one_story(archive):
    s = p.who_tells_the_story(p.linked_groups(p.latest(archive)))
    cg = s[s["parties"] == "Cruise LLC + General Motors, LLC"]
    assert (cg["who"] == "operator only").all()


def test_current_era_has_almost_no_dual_reports():
    g = p.linked_groups(p.latest(p.load("current")))
    assert g["sid"].nunique() <= 1
