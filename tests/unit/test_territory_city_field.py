"""territory.check_location: the excluded-city rule reads only the city, not the street."""

from app.services import territory


def test_street_named_after_excluded_city_is_fine():
    assert territory.check_location("95660", city="North Highlands").in_territory
    assert territory.check_location("North Highlands - 95660", city="North Highlands").in_territory
    assert territory.check_location("95814", city="Sacramento").in_territory


def test_excluded_city_is_still_refused():
    check = territory.check_location("95814", city="Roseville")
    assert not check.in_territory
    assert check.message == territory.OUT_OF_AREA_MESSAGE


def test_zip_rules_still_apply():
    assert not territory.check_location("95678", city="Sacramento").in_territory  # excluded ZIP
    assert not territory.check_location("90210", city="Sacramento").in_territory
    assert territory.check_location("", city="Sacramento").message == territory.MISSING_ZIP_MESSAGE


def test_without_city_matches_check_address():
    for text in ["123 Oak St, Roseville, CA 95814", "Sacramento - 95814", "95630"]:
        assert territory.check_location(text) == territory.check_address(text)
