"""Data shapes for RanchoFix, Report a street problem (CITY-101 to 106, doc 04 section 4).

Categories come from data/city/fix_categories.json. The chat collects answers in
ChatState.fields and turns them into a FixRequest only when the user taps Submit.
"""

from pydantic import BaseModel, Field


class FixQuestion(BaseModel):
    """An optional extra question for one category, e.g. "About how big is it?"."""

    id: str
    text: str
    chips: list[str] = Field(default_factory=list)


class FixCategory(BaseModel):
    """One RanchoFix category. The department ALWAYS comes from here, never from the AI."""

    id: str
    label: str
    department: str
    contact_key: str
    ai_hint: str
    keywords: list[str] = Field(default_factory=list)
    questions: list[FixQuestion] = Field(default_factory=list)
    notes: str = ""
    department_to_verify: bool = False


class FixPhone(BaseModel):
    label: str
    number: str


class FixEmergency(BaseModel):
    """What the RanchoFix emergency panel shows (doc 04 section 4.3, fix_safety.json)."""

    title: str
    steps: list[str]
    phones: list[FixPhone]  # 911 always first
    keyword: str  # the safety keyword that matched (for tests and the log, never user text)
    power_line: bool = False
    power_line_note: str = ""  # "Downed power lines are SMUD's job..." when power_line
    smud_page: str | None = None  # route to the SMUD Report an issue page when power_line
