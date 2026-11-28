"""City refresh tool, parsing the permit chart and Forms page (CITY-702).

Uses small hand-written samples in tests/fixtures/city_pages/ (no copies of City documents).
"""

import json
from pathlib import Path

import pytest

from scripts.city_refresh import parse_permits as parse

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "city_pages"
ROWS = json.loads((FIXTURES / "permit_chart_rows.json").read_text("utf-8"))["rows"]
FORMS_TEXT = (FIXTURES / "forms_page.txt").read_text("utf-8")
FORMS_HTML = (FIXTURES / "forms_page.html").read_text("utf-8")
BASE = "https://www.cityofranchocordova.org"


@pytest.mark.parametrize(
    ("cell", "expected"),
    [
        ("YES", ("yes", "")),
        ("NO", ("no", "")),
        ("NO, if under 7\ufffd high", ("depends", "if under 7' high")),
        (
            "NO, less than 10%, or\n1,000 SF whichever\nis less",
            ("depends", "less than 10%, or 1,000 SF whichever is less"),
        ),
        ("YES, if over 30 inches", ("depends", "if over 30 inches")),
        ("ASK US", None),
        ("YES / NO", None),
        ("", None),
    ],
)
def test_read_permit_cell(cell, expected):
    assert parse.read_permit_cell(cell) == expected


def test_patio_cover_depends_on_120_square_feet():
    found = parse.find_chart_row(ROWS, "PATIO COVER, SHADE STRUCTURES, TRELLIS, SHEDS")

    assert found.value.permit_required == "depends"
    assert "120 SF" in found.value.condition
    assert parse.numbers_in(found.value.condition) == {"120"}


def test_water_heater_needs_a_permit():
    found = parse.find_chart_row(ROWS, "WATER HEATER")

    assert found.value.permit_required == "yes"
    assert found.value.condition == ""


def test_label_matching_ignores_case_newlines_apostrophes_and_bracket_notes():
    assert (
        parse.find_chart_row(ROWS, "ADU's (Accessory Dwelling Units)").value.permit_required
        == "yes"
    )
    assert parse.find_chart_row(ROWS, "adu\u2019s (accessory dwelling units)").value is not None
    hvac = parse.find_chart_row(ROWS, "AIR CONDITIONER AND HEATING, INCLUDING FURNACE REPLACEMENT")
    assert hvac.value.permit_required == "yes"


def test_missing_row_is_not_found():
    found = parse.find_chart_row(ROWS, "HOT TUB")

    assert found.value is None
    assert found.problem == "not on the chart"


def test_unclear_answer_is_not_found_never_a_guess():
    found = parse.find_chart_row(ROWS, "TREEHOUSE")

    assert found.value is None
    assert "unclear" in found.problem


def test_two_matching_rows_are_not_found():
    rows = [["DECK (Small)", "NO"], ["DECK (Large)", "YES"]]

    found = parse.find_chart_row(rows, "DECK")

    assert found.value is None
    assert found.problem == "2 rows match"


def test_exact_label_wins_over_bracket_note():
    rows = [["DECK", "YES"], ["DECK (Small)", "NO"]]

    assert parse.find_chart_row(rows, "DECK").value.permit_required == "yes"


def test_rows_not_used_by_any_project_are_listed():
    known = [
        "WATER HEATER",
        "FENCES",
        "RE-ROOF",
        "ROOF REPAIRS",
        "SOLAR PANELS",
        "ADU's (Accessory Dwelling Units)",
    ]

    unmatched = parse.unmatched_chart_labels(ROWS, known)

    assert "BIRD HOUSE (Small, freestanding)" in unmatched
    assert "PROJECT TYPE" not in unmatched
    assert "WATER HEATER" not in unmatched


def test_numbers_in_ignores_commas_and_units():
    assert parse.numbers_in("less than 10%, or 1,000 SF") == {"10", "1000"}
    assert parse.numbers_in("No numbers here") == set()


def test_forms_from_pdf_print_text():
    links = parse.form_links_from_text(FORMS_TEXT)
    by_name = {link.name: link.url for link in links}

    assert by_name["Reroof - Residential Permit"] == f"{BASE}/home/showpublisheddocument/901/222"
    assert (
        by_name["Pool and Spa - Residential Permit"] == f"{BASE}/home/showpublisheddocument/900/111"
    )
    # The link broke over two lines in the print
    assert (
        by_name["Plumbing PME - Residential Permit"] == f"{BASE}/home/showpublisheddocument/903/444"
    )
    # The name wrapped so only its code was left on the link line
    long_name = "Authorization of Agent to Act on Contractors Behalf for a Sample (RCB9999)"
    assert by_name[long_name] == f"{BASE}/home/showpublisheddocument/905/666"
    assert by_name["Roof Repair Policy (RCB1602)"] == f"{BASE}/home/showpublisheddocument/907/888"
    # Links that are not City documents are not forms
    assert all("showpublisheddocument" in link.url for link in links)


def test_forms_from_html():
    by_name = {link.name: link.url for link in parse.form_links_from_html(FORMS_HTML)}

    assert by_name["Reroof - Residential Permit"] == f"{BASE}/home/showpublisheddocument/901/222"
    assert (
        by_name["Mechanical PME - Residential Permit"]
        == f"{BASE}/home/showpublisheddocument/902/333"
    )
    assert "Not a document link" not in by_name


def test_view_source_save_is_unwrapped():
    saved = (
        '<span class="html-tag">&lt;a href="/home/showpublisheddocument/1/2"&gt;</span>'
        'Sample Form<span class="html-tag">&lt;/a&gt;</span>'
    )

    links = parse.form_links_from_html(saved)

    assert [(link.name, link.url) for link in links] == [
        ("Sample Form", f"{BASE}/home/showpublisheddocument/1/2")
    ]


def test_same_name_with_two_urls_is_reported_as_two():
    links = parse.form_links_from_text(FORMS_TEXT)

    assert len(parse.links_named(links, "Residential Structural Detail Sheets")) == 2
    assert parse.links_named(links, "reroof \u2013 residential permit") == [
        f"{BASE}/home/showpublisheddocument/901/222"
    ]
    assert parse.links_named(links, "Not on the page") == []


def test_document_id_and_version():
    assert parse.document_id(f"{BASE}/home/showpublisheddocument/901/222") == ("901", "222")
    assert parse.document_id(f"{BASE}/departments/x") is None
    links = parse.form_links_from_text(FORMS_TEXT)
    assert parse.links_with_document_id(links, "907") == [
        f"{BASE}/home/showpublisheddocument/907/888"
    ]


def test_rancho_cordova_online_link_from_pdf_print():
    text = (FIXTURES / "building_and_safety.txt").read_text("utf-8")

    url = parse.link_after_label(text, "Rancho Cordova Online")

    assert (
        url == f"{BASE}/residents/sample-services/apply-for-a-license-sample/rancho-cordova-online"
    )


def test_two_html_links_with_the_same_text_are_not_found():
    assert parse.link_for_label(FORMS_HTML.encode(), "html", "Sample Online") is None
    url = parse.link_for_label(FORMS_HTML.encode(), "html", "Reroof - Residential Permit")
    assert url == f"{BASE}/home/showpublisheddocument/901/222"
