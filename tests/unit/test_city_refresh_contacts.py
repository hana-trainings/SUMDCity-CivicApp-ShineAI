"""City refresh tool, Permit Services contact (CITY-704). Pure functions on hand-written samples."""

from pathlib import Path

import pytest

from scripts.city_refresh import compare
from scripts.city_refresh.parse_contacts import (
    find_contact,
    find_street_address,
    format_phone,
)

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "city_pages"
BUILDING = (FIXTURES / "building_and_safety.txt").read_text("utf-8")
CONTACT_US = (FIXTURES / "contact_us.txt").read_text("utf-8")
BUILDING_URL = "https://www.cityofranchocordova.org/departments/building"
CONTACT_URL = "https://www.cityofranchocordova.org/residents/contact-us"
LABELS = ["Building and Safety Division"]


def _contacts(**fields):
    entry = {
        "name": "Permit Services",
        "phone": "916-555-0142",
        "email": "PermitServices@cityofranchocordova.org",
        "address": "City Hall, 1234 Sample Park Drive, Sample City, CA 95670",
        "verified_on": "2026-11-27",
    }
    return {"contacts": {"permit_services": {**entry, **fields}}}


PAGES = [(BUILDING_URL, BUILDING), (CONTACT_URL, CONTACT_US)]


@pytest.mark.parametrize(
    ("text", "phone"),
    [
        ("call 916.851.8760.", "916-851-8760"),
        ("call (916) 851-8760", "916-851-8760"),
        ("call 916-851-8760", "916-851-8760"),
        ("no phone here", None),
    ],
)
def test_format_phone(text, phone):
    assert format_phone(text) == phone


def test_phone_and_email_are_read_after_their_label():
    values = find_contact(BUILDING, LABELS)

    assert values.phone == "916-555-0142"
    assert values.email == "PermitServices@cityofranchocordova.org"


def test_the_mention_with_contact_details_wins():
    text = "Our Building and Safety Division keeps you safe. " + "x " * 200 + BUILDING

    assert find_contact(text, LABELS).phone == "916-555-0142"


def test_label_not_on_page():
    assert find_contact(CONTACT_US, LABELS) is None


def test_street_address_by_place():
    assert find_street_address(CONTACT_US, "City Hall") == "1234 Sample Park Drive"
    assert find_street_address(BUILDING, "City Hall") is None


def test_same_contact_gives_no_changes():
    findings = compare.compare_contacts(_contacts(), PAGES)

    assert findings.changes == []
    assert findings.not_found == []
    assert findings.notes == []


def test_new_phone_is_a_change_from_the_page_it_was_found_on():
    findings = compare.compare_contacts(_contacts(phone="916-555-0000"), PAGES)

    [change] = findings.changes
    assert change.where == "contacts.permit_services.phone"
    assert (change.old, change.new) == ("916-555-0000", "916-555-0142")
    assert change.source_url == BUILDING_URL
    assert not change.blocked


def test_email_with_other_capitals_is_not_a_change():
    findings = compare.compare_contacts(
        _contacts(email="permitservices@cityofranchocordova.org"), PAGES
    )

    assert findings.changes == []


def test_missing_label_keeps_old_values_and_reports_not_found():
    findings = compare.compare_contacts(_contacts(), [(CONTACT_URL, CONTACT_US)])

    assert findings.changes == []
    assert 'label "Building and Safety Division" not on the pages' in findings.not_found[0]


def test_email_off_the_city_domain_is_blocked():
    page = "contact the Building and Safety Division at permits@cityofrc.us or 916.555.0142."

    [change] = compare.compare_contacts(_contacts(), [(BUILDING_URL, page)]).changes

    assert change.field == "email"
    assert "cityofranchocordova.org" in change.blocked


def test_different_street_is_only_a_note():
    findings = compare.compare_contacts(_contacts(address="City Hall, 9 Other Road"), PAGES)

    assert findings.changes == []
    assert "check by hand" in findings.notes[0]
