"""Data shapes for Report Issue (SMUD-301 to 306, source spec section 6.3).

The chat collects answers into ChatState.fields; the flows turn them into one of these
reports before a case file is written. Enum values (light types, cities, ...) are checked
by the flow services against the seed JSON, so these models only hold the shapes.
"""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field

PHONE_PLACEHOLDER = "0000000000"  # stored when the customer skips the phone (source 6.3.3)
DEMO_NOTE = "This demo did not send your report to SMUD."


class IssueType(StrEnum):
    """Every issue type the old app knew about (reference values)."""

    STREETLIGHT_OUT = "streetlight_out"
    STREETLIGHT_FLICKERING = "streetlight_flickering"
    STREETLIGHT_ALWAYS_ON = "streetlight_always_on"
    POWER_THEFT = "power_theft"
    POLE_GRAFFITI = "pole_graffiti"
    TREE_DOWN = "tree_down"
    TREE_ON_LINE = "tree_on_line"
    POWER_OUTAGE = "power_outage"
    DAMAGED_EQUIPMENT = "damaged_equipment"
    DOWNED_LINE = "downed_line"
    EXPOSED_LINE = "exposed_line"
    OTHER = "other"


# Source 6.3.1: these always go to the emergency panel, never to a case file.
EMERGENCY_ISSUES = frozenset(
    {
        IssueType.DOWNED_LINE,
        IssueType.EXPOSED_LINE,
        IssueType.TREE_ON_LINE,
        IssueType.DAMAGED_EQUIPMENT,
    }
)

ReportKind = Literal["streetlight", "power_theft"]


class StreetlightReport(BaseModel):
    """Dark street light report, fields in the order of source 6.3.3."""

    light_type: str
    ud_number: str = "unknown"  # "unknown" when the customer skips the pole number
    problem_types: list[str] = Field(min_length=1)
    city_zip: str
    house_number: str
    street_name: str
    street_suffix: str
    cross_streets: str = ""
    property_type: Literal["private", "public"]
    property_location: str
    contact_name: str = Field(min_length=1)
    phone_number: str = Field(pattern=r"^\d{10}$")
    email: str = ""
    additional_comments: str = Field(default="", max_length=250)

    def street_line(self) -> str:
        suffix = "" if self.street_suffix == "None" else self.street_suffix
        return " ".join(part for part in (self.house_number, self.street_name, suffix) if part)

    def territory_parts(self) -> tuple[str, str]:
        """(text with the ZIP, city name) for territory.check_location.

        Only the city is checked against excluded city names, so a street such as
        "Roseville Rd" in North Highlands is not refused.
        """
        return self.city_zip, self.city_zip.split(" - ")[0]


class PowerTheftReport(BaseModel):
    """Suspected power theft report, fields in the order of source 6.3.4."""

    incident_date: str = Field(pattern=r"^\d{2}/\d{2}/\d{4}$")  # mm/dd/yyyy
    offender_name: str = "unknown"
    address_line1: str = Field(min_length=3)
    address_line2: str = ""
    city: str = Field(min_length=2)
    zip_code: str = Field(pattern=r"^\d{5}$")
    location_type: Literal["home", "business"]
    incident_description: str = Field(min_length=10)
    contact_permission: Literal["yes", "no"]
    preferred_contact_method: Literal["phone", "email"] | None = None
    reporter_contact: str | None = None

    def territory_parts(self) -> tuple[str, str]:
        """(ZIP, city) for territory.check_location; the street is never keyword-checked."""
        return self.zip_code, self.city


class CaseReceipt(BaseModel):
    """What the customer sees after a report is saved (source 6.3.5)."""

    case_id: str = Field(pattern=r"^SMUD-\d{8}-[0-9A-F]{6}$")
    tracking_number: str
    report_type: ReportKind
    submitted_at: str  # ISO 8601, UTC
    official_form_url: str | None = None
    case_file: str
    # The exact JSON text that was saved, so the receipt can offer it as a download. On a
    # hosted demo the server's disk can't be opened, but the browser can download this.
    case_json: str = ""
    demo_note: str = DEMO_NOTE


class PhoneLink(BaseModel):
    label: str
    number: str


class WebLink(BaseModel):
    label: str
    url: str


class EmergencyInfo(BaseModel):
    """Everything the emergency panel shows. Built from emergency_contacts.json."""

    issue_type: IssueType
    heading: str = "Stay safe: move at least 35 feet away"
    instructions: list[str]
    phones: list[PhoneLink]  # 911 is always first (NFR-SAFE-03)
    links: list[WebLink]


class StepResult(BaseModel):
    """Outcome of applying one chat answer to the current flow step.

    ok=False means "ask again": `message` is a soft correction and `choices` (label, value)
    pairs replace the step's normal chips when given (e.g. two readings of a date).
    """

    ok: bool
    message: str = ""
    choices: list[tuple[str, str]] = Field(default_factory=list)
