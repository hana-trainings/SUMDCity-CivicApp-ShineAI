"""Equipment Advisor math (SMUD-601): what you save by moving appliances out of peak hours.

All rates, peak hours and appliance profiles come from data/smud/tou_schedules.json.
Plain Python, no Streamlit, so the unit tests can run it offline.
"""

from typing import Any

from app.models.smud_equipment import (
    ApplianceCost,
    EquipmentAdvisorInput,
    EquipmentAdvisorResult,
)
from app.services.seed_data import load_json

TOU_FILE = "smud/tou_schedules.json"

# Peak pricing only applies on weekdays (seed: peak_hours.days = "weekdays").
# A month has about 22 weekdays (52 weeks x 5 days / 12 months = 21.7), so we use 22.
WEEKDAYS_PER_MONTH = 22


def load_schedule() -> dict[str, Any]:
    """The Time-of-Day seed data (read-only, cached by load_json)."""
    return load_json(TOU_FILE)


def appliance_catalog() -> dict[str, dict[str, Any]]:
    """Appliance id -> {name, kwh_per_hour, typical_duration_hours}."""
    return load_schedule()["appliances"]


def peak_window_description() -> str:
    """Human words for the peak window, e.g. "Weekdays 5 PM to 8 PM"."""
    return load_schedule()["peak_hours"]["description"]


def _clock_to_hours(clock: str) -> float:
    """'17:30' -> 17.5"""
    hours, minutes = clock.split(":")
    return int(hours) + int(minutes) / 60


def peak_window_hours() -> tuple[float, float]:
    """Start and end of the peak window as decimal hours, e.g. (17.0, 20.0)."""
    peak = load_schedule()["peak_hours"]
    return _clock_to_hours(peak["start"]), _clock_to_hours(peak["end"])


def peak_window_length() -> float:
    """How many hours the peak window lasts (3 for 5 PM to 8 PM)."""
    start, end = peak_window_hours()
    return end - start


def advise(inputs: EquipmentAdvisorInput) -> EquipmentAdvisorResult:
    """Cost per hour at peak and off peak, and monthly savings if peak use is shifted."""
    rates = load_schedule()["rates"]
    peak_rate = rates["peak_rate_per_kwh"]
    off_peak_rate = rates["off_peak_rate_per_kwh"]
    window = peak_window_length()
    catalog = appliance_catalog()

    rows: list[ApplianceCost] = []
    for appliance_id in inputs.appliances:
        appliance = catalog.get(appliance_id)
        if appliance is None:
            continue  # unknown id: skip it rather than crash the chat
        kwh = appliance["kwh_per_hour"]
        # Only the part of a session inside the peak window costs peak prices. A 4-hour EV
        # charge started at 5 PM overlaps the 3-hour window for 3 hours, not 4.
        peak_hours = 0.0
        if inputs.runs_during_peak:
            peak_hours = min(appliance["typical_duration_hours"], window)
        savings = peak_hours * kwh * (peak_rate - off_peak_rate) * WEEKDAYS_PER_MONTH
        rows.append(
            ApplianceCost(
                appliance_id=appliance_id,
                name=appliance["name"],
                kwh_per_hour=kwh,
                peak_cost_per_hour=round(kwh * peak_rate, 4),
                off_peak_cost_per_hour=round(kwh * off_peak_rate, 4),
                peak_hours_per_day=peak_hours,
                monthly_savings=round(savings, 2),
            )
        )

    return EquipmentAdvisorResult(
        appliances=rows,
        runs_during_peak=inputs.runs_during_peak,
        peak_window=peak_window_description(),
        total_monthly_savings=round(sum(row.monthly_savings for row in rows), 2),
    )
