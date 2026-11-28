"""Tests for City demo cases and the City receipt (CITY-005)."""

import json
import re
from datetime import UTC, datetime
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.components.city_receipt import CITY_RECEIPT_DISCLAIMER
from app.services.city import city_cases
from app.services.seed_data import load_json

ID_PATTERN = re.compile(r"^RCC-\d{8}-[0-9A-F]{6}$")


def test_city_id_format():
    case_id = city_cases.new_city_id(datetime(2026, 11, 27, tzinfo=UTC))
    assert ID_PATTERN.match(case_id)
    assert case_id.startswith("RCC-20261127-")


def test_city_ids_are_random():
    assert len({city_cases.new_city_id() for _ in range(20)}) > 1


def test_save_city_case_writes_file(cases_dir):
    case_id, path = city_cases.save_city_case(
        "fix", {"category": "pothole", "zip_code": "95670", "photo_attached": True}
    )
    assert ID_PATTERN.match(case_id)
    assert path == cases_dir / f"city_{case_id}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["case_id"] == case_id
    assert data["feature"] == "fix"
    assert data["sent_to_city"] is False
    assert data["category"] == "pothole"
    assert data["photo_attached"] is True
    assert datetime.fromisoformat(data["saved_at"])


def test_record_cannot_override_sent_to_city(cases_dir):
    _, path = city_cases.save_city_case("fix", {"sent_to_city": True, "case_id": "fake"})
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["sent_to_city"] is False
    assert data["case_id"] != "fake"


def test_photo_bytes_are_never_saved(cases_dir):
    with pytest.raises(ValueError):
        city_cases.save_city_case("fix", {"photo": b"\xff\xd8\xff"})
    assert not cases_dir.exists() or not list(cases_dir.iterdir())


def test_city_case_files_are_git_ignored():
    gitignore = Path(__file__).resolve().parents[2] / ".gitignore"
    assert "data/submitted_cases/city_*.json" in gitignore.read_text(encoding="utf-8")


def test_connect_url_comes_from_contacts():
    links = load_json("city/city_contacts.json")["links"]
    assert city_cases.connect_url() == links["rancho_cordova_connect"]["url"]


def _receipt_app() -> None:
    from app.components.city_receipt import city_receipt

    city_receipt(
        "RCC-20261127-ABC123",
        [("Department", "Public Works"), ("Location", "<b>Main St</b>")],
        "https://example.org/connect",
    )


def test_city_receipt_shows_id_rows_link_and_disclaimer():
    at = AppTest.from_function(_receipt_app, default_timeout=30)
    at.run()
    assert not at.exception, at.exception
    html = " ".join(element.proto.body for element in at.get("html"))
    assert "Demo reference number" in html
    assert "RCC-20261127-ABC123" in html
    assert "Public Works" in html
    assert "&lt;b&gt;Main St&lt;/b&gt;" in html  # user text is escaped
    assert at.caption[0].value == CITY_RECEIPT_DISCLAIMER
    assert "not a real City number" in CITY_RECEIPT_DISCLAIMER
    link = at.get("link_button")[0]
    assert link.proto.label == "Rancho Cordova Connect"
    assert link.proto.url == "https://example.org/connect"
