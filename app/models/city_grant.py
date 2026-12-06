"""Data shapes for the Grant navigator (RanchoGrant, doc 04 section 7.2, CITY-402).

They mirror data/city/grants.json. Cycle dates are parsed as `date`, so the deadline
rules can compare them with today's date.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

CycleStatus = Literal["open", "upcoming", "closed", "unknown"]
Eligibility = Literal["likely_eligible", "check_with_staff", "likely_not_eligible"]


class GrantCycle(BaseModel):
    label: str
    opens: date | None = None
    closes: date | None = None
    early_deadline: date | None = None
    early_deadline_note: str = ""
    pattern: str = ""  # e.g. "Opens each year in the first week of February..."
    decision_note: str = ""


class GrantLink(BaseModel):
    name: str
    url: str


class GrantProgram(BaseModel):
    id: str
    name: str
    summary: str
    who_can_apply: list[str]  # org type ids, e.g. "nonprofit"
    who_can_apply_text: str
    must_benefit_rancho_cordova: bool = False
    must_be_free_and_open: bool = False
    # True: federal or other rules our questions can't check, so never "likely eligible".
    needs_staff_review: bool = False
    fit_note: str = ""  # one line on who the program is meant for (CITY-405 AC3)
    grant_types: list[str] = Field(default_factory=list)
    criteria: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    funds_not_for: str = ""
    amount_max: int | None = None  # None: no maximum stated
    amount_note: str = ""
    cycle: GrantCycle
    apply_how: str
    portal_url: str | None = None
    application_email: str | None = None
    documents: list[str] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)
    reporting: list[str] = Field(default_factory=list)
    links: list[GrantLink] = Field(default_factory=list)
    contact_key: str
    source_url: str
    verified_on: str


class GrantQuestion(BaseModel):
    """One eligibility question (CITY-403). Chip labels map to the values the rules use."""

    id: str
    text: str
    chips: dict[str, str] = Field(default_factory=dict)
    chips_from: str = ""  # "ceif.criteria": the chips are that program's criteria
    keywords: dict[str, list[str]] = Field(default_factory=dict)  # value -> phrases
    amount_top: dict[str, int | None] = Field(default_factory=dict)  # amount chip -> top


class RedFlag(BaseModel):
    keywords: list[str]
    reason: str


class EligibilityResult(BaseModel):
    """What check_eligibility returns: a result and plain reasons (CITY-404)."""

    program_id: str
    result: Eligibility
    reasons: list[str] = Field(default_factory=list)
