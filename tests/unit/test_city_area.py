"""Tests for the City area check (CITY-002). ZIP lists and messages come from the data file."""

import pytest

from app.services.city.city_area import check_address_url, check_city_area, find_zip
from app.services.seed_data import load_json

AREA = load_json("city/city_area.json")


@pytest.mark.parametrize("zip_code", AREA["core_zips"])
def test_core_zips_are_inside(zip_code):
    result = check_city_area(zip_code)
    assert result.status == "inside"
    assert result.zip_code == zip_code
    assert result.message == AREA["messages"]["inside"]
    assert result.can_submit


@pytest.mark.parametrize("zip_code", AREA["shared_zips"])
def test_shared_zips_are_maybe_and_can_still_be_saved(zip_code):
    result = check_city_area(zip_code)
    assert result.status == "maybe"
    assert result.message == AREA["messages"]["maybe"]
    assert result.can_submit


@pytest.mark.parametrize("text", ["95814", "Folsom, CA 95630", "10001"])
def test_other_zips_are_outside(text):
    result = check_city_area(text)
    assert result.status == "outside"
    assert result.message == AREA["messages"]["outside"]
    assert not result.can_submit


@pytest.mark.parametrize("text", ["", "near the park on Main Street", "call 916", "9567"])
def test_no_zip(text):
    result = check_city_area(text)
    assert result.status == "no_zip"
    assert result.zip_code is None
    assert result.message == AREA["messages"]["no_zip"]
    assert not result.can_submit


def test_zip_inside_a_street_address():
    result = check_city_area("2729 Prospect Park Drive, Rancho Cordova, CA 95670")
    assert (result.status, result.zip_code) == ("inside", "95670")


def test_zip_plus_four():
    result = check_city_area("Zinfandel Dr and White Rock Rd, 95742-1234")
    assert (result.status, result.zip_code) == ("inside", "95742")


def test_five_digit_house_number_is_not_the_zip():
    # The ZIP is at the end of an address; a 5-digit house number must not win.
    assert find_zip("10850 Gold Center Dr, Rancho Cordova, CA 95670") == "95670"
    assert check_city_area("10850 Gold Center Dr, Sacramento 95814").status == "outside"


def test_check_address_url_comes_from_data():
    assert check_address_url() == AREA["check_address_url"]
