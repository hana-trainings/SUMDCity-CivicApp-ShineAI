"""Catalog matching and intent rules (SMUD-401). Rule-based: no OpenAI, no network."""

import pytest

from app.models.smud_incentives import IncentiveQuery
from app.services.smud import incentive_intent as intent
from app.services.smud.incentives import find_incentives, fuel_matters, income_programs_exist


def ids(**query) -> list[str]:
    return [m.program_id for m in find_incentives(IncentiveQuery(**query))]


def test_ev_charger_homeowner_best_match_is_charge_at_home():
    assert ids(equipment_type="ev_charger", applicant_type="homeowner")[0] == "smud_charge_at_home"


def test_ev_vehicle_also_surfaces_charger_programs():
    found = ids(equipment_type="ev_vehicle")
    assert "smud_charge_at_home" in found
    assert "clean_cars_4_all" in found or "ev_advisor_resources" in found


def test_heat_pump_water_heater_with_gas():
    assert "hp_water_heater" in ids(equipment_type="heat_pump_water_heater", current_fuel="gas")


def test_heat_pump_hvac_with_gas():
    assert ids(equipment_type="heat_pump_hvac", current_fuel="gas")[0] == "hp_hvac_residential"


def test_electric_answer_fits_either_electric_kind():
    found = ids(equipment_type="heat_pump_water_heater", current_fuel="electric")
    assert "hp_water_heater" in found


def test_appliances_return_appliance_programs():
    found = ids(equipment_type="home_appliances")
    assert "energy_star_refrigerator" in found
    assert "home_appliance_rebates" in found


def test_out_of_territory_returns_nothing():
    assert ids(equipment_type="ev_charger", in_smud_territory=False) == []


def test_business_only_sees_commercial_programs():
    found = ids(equipment_type="commercial_ev_charging", applicant_type="business")
    assert found == ["commercial_ev_charging"]
    assert ids(equipment_type="home_appliances", applicant_type="business") == []


def test_applicant_mismatch_is_not_matched():
    # The HVAC rebate is for homeowners and landlords only.
    found = ids(equipment_type="heat_pump_hvac", applicant_type="renter")
    assert "hp_hvac_residential" not in found


def test_income_only_program_needs_income_flag():
    assert "income_qualified_weatherization" not in ids(equipment_type="weatherization")
    found = ids(equipment_type="weatherization", income_qualified=True)
    assert "income_qualified_weatherization" in found


def test_fuel_mismatch_is_flagged_not_approved():
    matches = find_incentives(
        IncentiveQuery(equipment_type="induction_cooktop", current_fuel="propane")
    )
    assert matches
    assert any("may not qualify" in reason for reason in matches[0].match_reasons)


def test_every_match_links_the_official_page():
    for match in find_incentives(IncentiveQuery(equipment_type="ev_vehicle")):
        assert match.official_url.startswith("https://")


def test_fuel_and_income_helpers_read_the_catalog():
    assert fuel_matters("heat_pump_water_heater")
    assert not fuel_matters("ev_charger")
    assert income_programs_exist("heat_pump_hvac")
    assert not income_programs_exist("smart_thermostat")


# --- intent rules -------------------------------------------------------------


def test_demo_starter_extracts_everything():
    fields = intent.extract_from_text("EV charger incentive — I'm a homeowner in Folsom.")
    assert fields["equipment_type"] == "ev_charger"
    assert fields["applicant_type"] == "homeowner"
    assert fields["in_smud_territory"] is True


@pytest.mark.parametrize(
    ("text", "equipment"),
    [
        ("heat pump water heater", "heat_pump_water_heater"),
        ("thinking about a heat pump", "heat_pump_hvac"),
        ("buying new applicances any rebates?", "home_appliances"),
        ("I want to buy an electric car", "ev_vehicle"),
        ("workplace charging for my business", "commercial_ev_charging"),
    ],
)
def test_equipment_rules(text, equipment):
    assert intent.extract_from_text(text)["equipment_type"] == equipment


def test_whole_words_only():
    # "range" must not match "Orangevale", and "ev" must not match "every".
    fields = intent.extract_from_text("I live in Orangevale and save every month")
    assert "equipment_type" not in fields
    assert fields["in_smud_territory"] is True


@pytest.mark.parametrize(
    ("text", "inside"),
    [
        ("I live in Roseville", False),
        ("ZIP 95661", False),
        ("ZIP 95814", True),
        ("I'm in SMUD territory", True),
        ("we have PG&E", False),
    ],
)
def test_territory_detection(text, inside):
    assert intent.detect_territory(text) is inside


def test_no_location_means_unknown():
    assert intent.detect_territory("heat pump please") is None


def test_electric_car_is_not_a_fuel():
    assert "current_fuel" not in intent.extract_from_text("electric car")
    assert intent.extract_from_text("my old water heater is gas")["current_fuel"] == "gas"


def test_income_detection():
    assert intent.detect_income("I may qualify for income-based help") is True
    assert intent.detect_income("not low income") is False
    assert intent.detect_income("heat pump") is None


def test_search_query_is_tuned_and_short():
    assert intent.build_search_query({"equipment_type": "ev_charger"}) == "Charge@Home"
    business = {"equipment_type": "ev_charger", "applicant_type": "business"}
    assert intent.build_search_query(business) == "commercial ev"
    assert "rebates for my home" in intent.search_fallback_queries({"equipment_type": "ev_charger"})


def test_live_query_uses_users_words_when_no_equipment():
    query, fallbacks = intent.build_live_query("help paying my bill!")
    assert query == "help paying my bill"
    assert fallbacks
    assert intent.build_live_query("EV charger rebates")[0] == "Charge@Home"
    assert intent.build_live_query("???") == ("", [])
