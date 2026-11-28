"""City refresh tool, comparing and validating (CITY-703). Pure functions, no files, no network."""

import copy

import pytest

from scripts.city_refresh import compare
from scripts.city_refresh.parse_permits import FormLink

BASE = "https://www.cityofranchocordova.org"
CHART = f"{BASE}/home/showpublisheddocument/1/1"
DOC = f"{BASE}/home/showpublisheddocument"

ROWS = [
    ["PROJECT TYPE", "PERMIT REQUIRED?"],
    ["FENCES", "NO, if under 7\u2019 high"],
    ["WATER HEATER", "YES"],
    ["RE-ROOF", "YES"],
    ["ROOF REPAIRS", "NO, less than 10%, or 1,000 SF whichever is less"],
    ["BIRD HOUSE", "NO"],
]

FENCE = {
    "id": "fence",
    "chart_label": "FENCES",
    "forms_label": None,
    "permit_required": "depends",
    "exempt_when": "No permit if it is under 7 feet high.",
    "questions": [{"id": "seven_feet", "text": "Will the fence be 7 feet high or taller?"}],
    "forms": [],
    "verified_on": "2026-11-27",
}
WATER_HEATER = {
    "id": "water_heater",
    "chart_label": "WATER HEATER",
    "forms_label": "Plumbing PME - Residential Permit",
    "permit_required": "yes",
    "exempt_when": "",
    "questions": [],
    "forms": [{"name": "Plumbing PME - Residential Permit", "url": f"{DOC}/20/100"}],
    "verified_on": "2026-11-27",
}
ROOF = {
    "id": "roof",
    "chart_label": "RE-ROOF",
    "chart_label_extra": "ROOF REPAIRS",
    "permit_required": "depends",
    "exempt_when": "A re-roof needs a permit. Repairs don't when under 10% or 1,000 square feet.",
    "questions": [{"id": "small_repair", "text": "Is this a small repair?"}],
    "forms": [],
}


def _permits(*projects):
    return {"shared": {"apply_url": f"{BASE}/apply"}, "projects": copy.deepcopy(list(projects))}


def _rows_with(label, answer):
    return [row if row[0] != label else [label, answer] for row in ROWS]


def test_same_chart_gives_no_changes():
    findings = compare.compare_chart(_permits(FENCE, WATER_HEATER, ROOF), ROWS, CHART)

    assert findings.changes == []
    assert findings.not_found == []
    assert findings.new_on_site == ["BIRD HOUSE"]


def test_friendly_exempt_text_is_kept_when_the_numbers_match():
    # The chart says "NO, if under 7' high"; the JSON says it in friendlier words. Not a change.
    findings = compare.compare_chart(_permits(FENCE), ROWS, CHART)

    assert findings.changes == []


def test_new_number_rewrites_exempt_when_and_flags_old_question():
    rows = _rows_with("FENCES", "NO, if under 8\u2019 high")

    findings = compare.compare_chart(_permits(FENCE), rows, CHART)

    [change] = findings.changes
    assert change.where == "projects[fence].exempt_when"
    assert change.new == "No permit if under 8 feet high."
    assert not change.blocked
    assert 'question "seven_feet" still says 7' in change.note
    assert change.source_url == CHART


def test_yes_to_no_is_always_blocked():
    findings = compare.compare_chart(
        _permits(WATER_HEATER), _rows_with("WATER HEATER", "NO"), CHART
    )

    [change] = findings.blocked
    assert change.field == "permit_required"
    assert "manual review" in change.blocked


def test_no_to_yes_is_allowed_and_clears_exempt_when():
    rows = _rows_with("FENCES", "YES")
    fence = {**FENCE, "permit_required": "no"}

    findings = compare.compare_chart(_permits(fence), rows, CHART)

    assert {c.field: c.new for c in findings.allowed} == {
        "permit_required": "yes",
        "exempt_when": "",
    }


def test_depends_without_questions_is_blocked():
    rows = _rows_with("WATER HEATER", "YES, if over 50 gallons")

    findings = compare.compare_chart(_permits(WATER_HEATER), rows, CHART)

    assert len(findings.blocked) == 2  # permit_required, and exempt_when blocked with it
    assert "questions" in findings.blocked[0].blocked


def test_roof_uses_both_rows():
    rows = _rows_with("ROOF REPAIRS", "NO, less than 20%, or 1,000 SF whichever is less")

    [change] = compare.compare_chart(_permits(ROOF), rows, CHART).changes

    assert change.field == "exempt_when"
    assert change.new.startswith("Re-roof: permit needed. Roof repairs: no permit if less than 20%")
    assert not change.blocked


def test_missing_extra_row_is_not_found_and_nothing_changes():
    rows = [row for row in ROWS if row[0] != "ROOF REPAIRS"]

    findings = compare.compare_chart(_permits(ROOF), rows, CHART)

    assert findings.changes == []
    assert 'roof: chart row "ROOF REPAIRS": not on the chart' in findings.not_found[0]


@pytest.mark.parametrize(
    ("text", "source", "problem"),
    [
        ("No permit if under 8 feet high.", "NO, if under 8' high", ""),
        (
            "No permit if under 9 feet high.",
            "NO, if under 8' high",
            "numbers not in the chart text: 9",
        ),
        ("", "NO, if under 8' high", "empty"),
        ("x" * 200, "NO, if long", "200 characters (limit 199)"),
    ],
)
def test_exempt_when_rules(text, source, problem):
    assert compare.exempt_problem(text, "depends", source) == problem


@pytest.mark.parametrize(
    ("url", "allowed"),
    [
        (f"{BASE}/departments/x", True),
        ("https://cityofranchocordova.org/x", True),
        ("https://www.codepublishing.com/CA/RanchoCordova/", True),
        ("http://www.cityofranchocordova.org/x", False),
        ("https://www.cityofrc.us/permits", False),  # Rancho Cucamonga
        ("https://www.cordovarpd.gov/", False),  # the park district
        ("https://www.cityofranchocordova.org.example.com/x", False),
        ("https://www.codepublishing.com/CA/Elsewhere/", False),
    ],
)
def test_url_rules_reject_lookalike_sites(url, allowed):
    assert (compare.url_problem(url) == "") is allowed


def test_lookalike_apply_url_is_blocked():
    findings = compare.compare_apply_url(_permits(), "https://www.cityofrc.us/apply", CHART)

    [change] = findings.blocked
    assert "cityofrc.us" in change.blocked


def test_apply_url_not_found_is_reported():
    findings = compare.compare_apply_url(_permits(), None, CHART)

    assert findings.changes == []
    assert "apply_url" in findings.not_found[0]


def test_same_form_with_new_version_is_document_updated():
    links = [FormLink("Plumbing PME - Residential Permit", f"{DOC}/20/200")]

    [change] = compare.compare_forms(_permits(WATER_HEATER), links, CHART).changes

    assert change.new == [{"name": "Plumbing PME - Residential Permit", "url": f"{DOC}/20/200"}]
    assert "document updated (new version)" in change.note
    assert not change.blocked


def test_form_found_by_name_when_document_id_changed():
    links = [FormLink("Plumbing PME \u2013 Residential Permit", f"{DOC}/99/300")]

    [change] = compare.compare_forms(_permits(WATER_HEATER), links, CHART).changes

    assert change.new[0]["url"] == f"{DOC}/99/300"
    assert "new document link" in change.note


def test_form_name_with_two_links_is_not_found():
    links = [
        FormLink("Plumbing PME - Residential Permit", f"{DOC}/31/1"),
        FormLink("Plumbing PME - Residential Permit", f"{DOC}/32/1"),
    ]

    findings = compare.compare_forms(_permits(WATER_HEATER), links, CHART)

    assert findings.changes == []
    assert "appears 2 times" in findings.not_found[0]


def test_unchanged_forms_give_no_change():
    links = [FormLink("Plumbing PME - Residential Permit", f"{DOC}/20/100")]

    assert compare.compare_forms(_permits(WATER_HEATER), links, CHART).changes == []


def test_forms_label_is_added_when_missing():
    project = {**WATER_HEATER, "forms": []}
    links = [FormLink("Plumbing PME - Residential Permit", f"{DOC}/20/100")]

    [change] = compare.compare_forms(_permits(project), links, CHART).changes

    assert change.new == [{"name": "Plumbing PME - Residential Permit", "url": f"{DOC}/20/100"}]


def test_form_link_off_the_city_site_is_blocked():
    links = [FormLink("Plumbing PME - Residential Permit", "https://www.cityofrc.us/doc/20/9")]
    project = {**WATER_HEATER, "forms": []}

    [change] = compare.compare_forms(_permits(project), links, CHART).changes

    assert "cityofrc.us" in change.blocked
