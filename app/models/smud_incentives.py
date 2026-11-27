"""Data shapes for the Incentive Finder and Incentive live search (SMUD-401, 402, 501).

The enum values match the strings used in data/smud/incentives.json, so a program's
`equipment_types`, `applicant_types` and `fuel_types` can be compared directly.
"""

from enum import StrEnum

from pydantic import BaseModel, Field


class ApplicantType(StrEnum):
    HOMEOWNER = "homeowner"
    RENTER = "renter"
    LANDLORD = "landlord"
    BUSINESS = "business"


class EquipmentType(StrEnum):
    HEAT_PUMP_HVAC = "heat_pump_hvac"
    HEAT_PUMP_WATER_HEATER = "heat_pump_water_heater"
    INDUCTION_COOKTOP = "induction_cooktop"
    EV_VEHICLE = "ev_vehicle"
    EV_CHARGER = "ev_charger"
    SMART_THERMOSTAT = "smart_thermostat"
    INSULATION = "insulation"
    WEATHERIZATION = "weatherization"
    HOME_APPLIANCES = "home_appliances"
    COMMERCIAL_HVAC = "commercial_hvac"
    COMMERCIAL_REFRIGERATION = "commercial_refrigeration"
    COMMERCIAL_EV_CHARGING = "commercial_ev_charging"


class FuelType(StrEnum):
    """What the old equipment runs on. ANY means "not asked / not sure"."""

    GAS = "gas"
    PROPANE = "propane"
    ELECTRIC = "electric"  # the customer said "electric" without saying old or standard
    ELECTRIC_OLD = "electric_old"
    ELECTRIC_STANDARD = "electric_standard"
    ANY = "any"


class IncentiveQuery(BaseModel):
    """What the customer told us, after defaults are applied."""

    equipment_type: EquipmentType
    applicant_type: ApplicantType = ApplicantType.HOMEOWNER
    current_fuel: FuelType = FuelType.ANY
    in_smud_territory: bool = True
    income_qualified: bool = False
    already_purchased: bool = False


class IncentiveMatch(BaseModel):
    """One catalog program that may fit. Eligibility is always preliminary."""

    program_id: str
    name: str
    match_score: float
    incentive_min: float
    incentive_max: float
    eligibility: str
    required_documents: list[str] = Field(default_factory=list)
    contractor_required: bool = False
    application_steps: list[str] = Field(default_factory=list)
    deadline: str = ""
    official_url: str
    match_reasons: list[str] = Field(default_factory=list)


class SearchHit(BaseModel):
    """One page from the smud.org site search. Title and snippet are untrusted text."""

    title: str
    url: str
    snippet: str = ""
