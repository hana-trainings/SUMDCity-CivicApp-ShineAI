"""Tests for app/services/territory.py (CORE-04, source section 7.1)."""

import pytest

from app.services import territory
from app.services.seed_data import load_json


@pytest.mark.parametrize(
    "text",
    [
        "95814",  # allowlisted
        "123 Main St, Sacramento, CA 95814",  # full address
        "Rancho Cordova - 95670",  # city chip
        "95898",  # 958 prefix, not in list
        "Elk Grove 95758-1234",  # ZIP+4
    ],
)
def test_in_territory(text):
    assert territory.check_address(text).in_territory


@pytest.mark.parametrize(
    "text",
    [
        "95677",  # rule 2: excluded ZIP
        "Roseville - 95661",  # excluded ZIP and city
        "95762",  # rule 4: 957 not allowlisted
        "90210",  # rule 5: anything else
        "123 Oak St, Roseville, CA 95814",  # rule 6: excluded city wins over a good ZIP
    ],
)
def test_out_of_territory(text):
    result = territory.check_address(text)
    assert not result.in_territory
    assert result.message


def test_missing_zip_asks_for_one():
    result = territory.check_address("123 Main St")
    assert result.zip_code is None
    assert "ZIP" in result.message


def test_check_zip_cleans_input():
    assert territory.check_zip(" 95814 ").in_territory
    assert not territory.check_zip("958").in_territory


def test_city_chips_are_filtered():
    choices = load_json("smud/dark_streetlight_schema.json")["cityZips"]
    kept = territory.filter_city_zip_choices(choices)
    assert "Sacramento - 95814" in kept
    assert not any(c.startswith("Roseville") for c in kept)
    assert "Folsom - 95762" not in kept
    assert len(kept) == len(choices) - 4


def test_official_lookup_url():
    assert territory.official_lookup_url().startswith("https://")
