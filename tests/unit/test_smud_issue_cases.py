"""Case file tests (SMUD-305, source 6.3.5)."""

import json
import re
from datetime import UTC, datetime

import pytest

from app.models.smud_issue import PowerTheftReport, StreetlightReport
from app.services.smud import issue_cases


def streetlight(**changes) -> StreetlightReport:
    values = {
        "light_type": "Hat",
        "problem_types": ["Burned out"],
        "city_zip": "Sacramento - 95814",
        "house_number": "915",
        "street_name": "I",
        "street_suffix": "Street",
        "property_type": "public",
        "property_location": "Street",
        "contact_name": "Sam",
        "phone_number": "0000000000",
    }
    values.update(changes)
    return StreetlightReport(**values)


def test_case_id_format():
    case_id = issue_cases.new_case_id(datetime(2026, 11, 27, tzinfo=UTC))
    assert re.fullmatch(r"SMUD-20261127-[0-9A-F]{6}", case_id)
    assert issue_cases.new_case_id() != issue_cases.new_case_id()


def test_receipt_carries_the_exact_saved_json(cases_dir):
    receipt = issue_cases.submit_case("streetlight", streetlight())
    path = cases_dir / receipt.case_file
    assert receipt.case_json == path.read_text(encoding="utf-8")
    assert json.loads(receipt.case_json)["case_id"] == receipt.case_id


def test_submit_writes_case_file(cases_dir):
    receipt = issue_cases.submit_case("streetlight", streetlight())
    path = cases_dir / f"case_{receipt.case_id}.json"
    assert path.is_file()
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["case_id"] == receipt.case_id == receipt.tracking_number
    assert record["report"]["ud_number"] == "unknown"


def test_out_of_territory_is_refused(cases_dir):
    with pytest.raises(issue_cases.OutOfTerritoryError):
        issue_cases.submit_case("streetlight", streetlight(city_zip="Roseville - 95678"))
    theft = PowerTheftReport(
        incident_date="01/05/2026",
        address_line1="1 Main St",
        city="Roseville",
        zip_code="95747",
        location_type="home",
        incident_description="Meter bypass seen.",
        contact_permission="no",
    )
    with pytest.raises(issue_cases.OutOfTerritoryError):
        issue_cases.submit_case("power_theft", theft)
    assert not cases_dir.exists() or not list(cases_dir.iterdir())
