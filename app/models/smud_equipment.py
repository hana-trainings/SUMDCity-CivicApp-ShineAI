"""Data shapes for the Equipment Advisor (SMUD-601)."""

from pydantic import BaseModel, Field


class EquipmentAdvisorInput(BaseModel):
    """What the chat collected: which appliances, and whether they run during peak hours."""

    appliances: list[str] = Field(min_length=1)  # keys from tou_schedules.json, e.g. "ev_charger"
    runs_during_peak: bool


class ApplianceCost(BaseModel):
    """One table row: what an hour costs at peak vs off peak, and the monthly savings."""

    appliance_id: str
    name: str
    kwh_per_hour: float
    peak_cost_per_hour: float
    off_peak_cost_per_hour: float
    peak_hours_per_day: float  # hours of each session that fall in the peak window (capped)
    monthly_savings: float


class EquipmentAdvisorResult(BaseModel):
    appliances: list[ApplianceCost]
    runs_during_peak: bool
    peak_window: str  # e.g. "Weekdays 5 PM to 8 PM", straight from the seed
    total_monthly_savings: float
