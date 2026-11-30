"""City seed data checks (story CITY-006): every file loads and follows the data rules in doc 04."""

import re

import pytest

from app.services.seed_data import load_json

CITY_FILES = [
    "city/city_area.json",
    "city/city_contacts.json",
    "city/fix_categories.json",
    "city/fix_safety.json",
    "city/waste_guide.json",
    "city/permits.json",
    "city/grants.json",
]
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PHONE = re.compile(r"^(911|\d{3}-\d{3}-\d{4})$")
BINS = {"recycling", "organics", "garbage", "ewaste", "hazardous"}


def _walk(node):
    """Yield every dict inside a JSON tree."""
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk(value)


@pytest.mark.parametrize("path", CITY_FILES)
def test_file_loads_and_has_last_updated(path):
    data = load_json(path)
    assert DATE.match(data["last_updated"])


@pytest.mark.parametrize("path", CITY_FILES)
def test_every_sourced_entry_has_a_verified_date_and_https_links(path):
    for entry in _walk(load_json(path)):
        if "source_url" in entry:
            assert entry["source_url"].startswith("https://"), entry["source_url"]
            assert DATE.match(entry.get("verified_on", "")), entry
        for key in ("url", "portal_url", "apply_url"):
            if entry.get(key):
                assert entry[key].startswith("https://"), entry[key]


@pytest.mark.parametrize("path", CITY_FILES)
def test_phone_numbers_use_one_format(path):
    for entry in _walk(load_json(path)):
        if isinstance(entry.get("phone"), str):
            assert PHONE.match(entry["phone"]), entry["phone"]


def test_contact_keys_point_to_real_contacts():
    contacts = load_json("city/city_contacts.json")["contacts"]
    linked = (
        "city/fix_categories.json",
        "city/fix_safety.json",
        "city/permits.json",
        "city/grants.json",
    )
    for path in linked:
        for entry in _walk(load_json(path)):
            if "contact_key" in entry:
                assert entry["contact_key"] in contacts, (path, entry["contact_key"])


def test_waste_items_use_known_bins_and_unique_names():
    guide = load_json("city/waste_guide.json")
    assert set(guide["bins"]) == BINS
    seen = set()
    for item in guide["items"]:
        assert item["bin"] in BINS, item["name"]
        for word in [item["name"], *item["aliases"]]:
            assert word.lower() not in seen, f"duplicate item word: {word}"
            seen.add(word.lower())


def test_waste_item_programs_exist():
    guide = load_json("city/waste_guide.json")
    programs = {p["id"] for p in guide["curbside_programs"]}
    for item in guide["items"]:
        if "program" in item:
            assert item["program"] in programs, item["name"]


def test_hazardous_items_show_a_safety_note_first():
    for item in load_json("city/waste_guide.json")["items"]:
        if item["bin"] == "hazardous":
            assert item["safety"], f"{item['name']} must show a safety note first"


def test_permit_projects_follow_the_rules():
    projects = load_json("city/permits.json")["projects"]
    ids = [p["id"] for p in projects]
    assert len(ids) == len(set(ids))
    assert len(projects) >= 8
    for project in projects:
        assert project["permit_required"] in {"yes", "no", "depends"}
        assert project["rule_source"] in {"city", "california_code"}
        if project["permit_required"] == "depends":
            assert project["questions"], f"{project['id']} needs questions"
        for question in project["questions"]:
            outcomes = set(question["chips"].values())
            assert outcomes <= {"yes", "no", "depends"}
            for label in question["chips"]:
                if not label.lower().startswith("not sure"):
                    continue
                # "Not sure" must never lead to "no permit" (story CITY-305 AC3)
                assert question["chips"][label] != "no"


def test_fix_categories_have_unique_ids_and_an_other_option():
    categories = load_json("city/fix_categories.json")["categories"]
    ids = [c["id"] for c in categories]
    assert len(ids) == len(set(ids))
    assert "other" in ids


def test_city_area_zip_lists_do_not_overlap():
    area = load_json("city/city_area.json")
    assert not set(area["core_zips"]) & set(area["shared_zips"])
    assert set(area["messages"]) == {"inside", "maybe", "outside", "no_zip"}


def test_grant_cycles_use_iso_dates():
    for program in load_json("city/grants.json")["programs"]:
        for key in ("opens", "closes", "early_deadline"):
            value = program["cycle"].get(key)
            if value is not None:
                assert DATE.match(value), (program["id"], key)
