"""Tests for app/services/seed_data.py (CORE-03) and the data files themselves."""

import pytest

from app.services.seed_data import SeedDataError, data_vintage, load_json

SMUD_FILES = [
    "smud_territory",
    "benchmarks",
    "rates",
    "tou_schedules",
    "incentives",
    "emergency_contacts",
    "dark_streetlight_schema",
    "power_theft_schema",
    "issue_forms",
    "metadata",
    "issue_keywords",
]


@pytest.mark.parametrize("name", SMUD_FILES)
def test_every_smud_file_loads(name):
    assert isinstance(load_json(f"smud/{name}.json"), dict)


def test_missing_file_names_the_file():
    with pytest.raises(SeedDataError, match="smud/nope.json"):
        load_json("smud/nope.json")


def test_data_vintage_comes_from_metadata():
    assert data_vintage() == "2026-07-05"


def test_time_of_day_rates_make_savings_possible():
    # The copied file had peak == off-peak, which made every savings estimate $0.
    rates = load_json("smud/tou_schedules.json")["rates"]
    assert rates["peak_rate_per_kwh"] > rates["off_peak_rate_per_kwh"]


def test_housing_defaults_cover_every_housing_type():
    defaults = load_json("smud/benchmarks.json")["housing_defaults"]
    for housing_type in ["single_family", "multifamily", "condo", "townhouse"]:
        assert defaults[housing_type]["home_size_sqft"] > 0


def test_emergency_keywords_match_the_spec():
    emergency = load_json("smud/issue_keywords.json")["emergency"]
    assert "downed line" in emergency["keywords"]
    assert set(emergency["issue_types"]) == {
        "downed_line",
        "exposed_line",
        "tree_on_line",
        "damaged_equipment",
    }
