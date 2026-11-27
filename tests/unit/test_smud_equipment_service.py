"""Equipment Advisor math (SMUD-601 AC3, AC3a). Expected numbers come from the seed file."""

import pytest

from app.models.smud_equipment import EquipmentAdvisorInput
from app.services.seed_data import load_json
from app.services.smud import equipment

SEED = load_json("smud/tou_schedules.json")
PEAK = SEED["rates"]["peak_rate_per_kwh"]
OFF_PEAK = SEED["rates"]["off_peak_rate_per_kwh"]
APPLIANCES = SEED["appliances"]


def run(appliances: list[str], at_peak: bool = True):
    return equipment.advise(EquipmentAdvisorInput(appliances=appliances, runs_during_peak=at_peak))


def test_peak_window_comes_from_seed():
    assert equipment.peak_window_hours() == (17.0, 20.0)
    assert equipment.peak_window_length() == 3.0
    assert equipment.peak_window_description() == SEED["peak_hours"]["description"]
    assert equipment.WEEKDAYS_PER_MONTH == 22


def test_dryer_costs_and_savings_match_seed_math():
    dryer = APPLIANCES["clothes_dryer"]
    row = run(["clothes_dryer"]).appliances[0]
    assert row.name == dryer["name"]
    assert row.peak_cost_per_hour == pytest.approx(dryer["kwh_per_hour"] * PEAK)
    assert row.off_peak_cost_per_hour == pytest.approx(dryer["kwh_per_hour"] * OFF_PEAK)
    hours = min(dryer["typical_duration_hours"], 3)
    expected = round(hours * dryer["kwh_per_hour"] * (PEAK - OFF_PEAK) * 22, 2)
    assert row.monthly_savings == expected
    assert row.monthly_savings == 14.62  # 1 h x 3 kWh x $0.2215 x 22 days


@pytest.mark.parametrize("appliance_id", list(APPLIANCES))
def test_every_appliance_saves_money_at_peak(appliance_id):
    assert run([appliance_id]).appliances[0].monthly_savings > 0


def test_ev_charger_counts_only_three_peak_hours():
    ev = APPLIANCES["ev_charger"]
    assert ev["typical_duration_hours"] > 3  # the cap matters for this appliance
    row = run(["ev_charger"]).appliances[0]
    assert row.peak_hours_per_day == 3
    assert row.monthly_savings == round(3 * ev["kwh_per_hour"] * (PEAK - OFF_PEAK) * 22, 2)
    assert row.monthly_savings == 105.26


def test_total_is_sum_of_rows():
    result = run(["ev_charger", "clothes_dryer"])
    assert result.total_monthly_savings == pytest.approx(
        sum(row.monthly_savings for row in result.appliances)
    )
    assert result.total_monthly_savings == 119.88
    assert result.peak_window == SEED["peak_hours"]["description"]


def test_not_at_peak_saves_nothing():
    result = run(["ev_charger", "pool_pump"], at_peak=False)
    assert result.total_monthly_savings == 0
    assert all(row.monthly_savings == 0 for row in result.appliances)
    # Costs per hour are still shown so the user can compare.
    assert all(row.peak_cost_per_hour > row.off_peak_cost_per_hour for row in result.appliances)


def test_unknown_appliance_is_skipped():
    result = run(["time_machine", "dishwasher"])
    assert [row.appliance_id for row in result.appliances] == ["dishwasher"]
