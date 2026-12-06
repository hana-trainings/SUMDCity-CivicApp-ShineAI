"""Data shapes for the Permit helper (RanchoPermit, doc 04 section 6.2, CITY-302).

They mirror data/city/permits.json. The chat code works with these models and never
reads raw JSON. Pydantic checks the values: permit_required can only be yes, no or depends.
"""

from typing import Literal

from pydantic import BaseModel, Field

# "yes" = permit likely required, "no" = likely no permit, "depends" = check with the City.
Outcome = Literal["yes", "no", "depends"]


class PermitQuestion(BaseModel):
    """A follow-up question whose answer changes the result (CITY-305)."""

    id: str
    text: str
    chips: dict[str, Outcome]  # chip label -> outcome, e.g. {"Not sure": "depends"}
    # Optional hand-written checklist lines added when the answer is "yes" (CITY-307 AC2).
    checklist_if_yes: list[str] = Field(default_factory=list)


class PermitForm(BaseModel):
    name: str
    url: str


class PermitProject(BaseModel):
    id: str
    name: str
    aliases: list[str] = Field(default_factory=list)
    summary: str
    permit_required: Outcome
    exempt_when: str = ""
    questions: list[PermitQuestion] = Field(default_factory=list)
    permit_type: str = ""
    documents: list[str] = Field(default_factory=list)
    forms: list[PermitForm] = Field(default_factory=list)
    rule_source: Literal["city", "california_code"] = "city"
    notes: str = ""
    source_url: str
    verified_on: str

    @property
    def words(self) -> list[str]:
        """The name plus every alias: all the phrases that point to this project."""
        return [self.name, *self.aliases]


class PermitShared(BaseModel):
    """Facts that apply to every project (contact, apply online, links)."""

    contact_key: str
    apply_how: str
    apply_url: str
    chart_url: str
    faq_url: str
    permit_expires: str = ""
    plan_review_time: str = ""
    own_plans: str = ""
    fire_review_note: str = ""
    maintenance_note: str = ""
    source_url: str
    verified_on: str


class PermitCatalog(BaseModel):
    last_updated: str
    shared: PermitShared
    projects: list[PermitProject]
