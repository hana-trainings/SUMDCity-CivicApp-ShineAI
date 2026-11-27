"""Suspected power theft flow (SMUD-304, source spec 6.3.4).

Same pattern as streetlight_flow: one question per step, answers stored in
ChatState.fields under the step name, and a stored key (even a skip) means "done".
Choices and the incident year bounds come from power_theft_schema.json.
"""

import re
from datetime import date, timedelta
from typing import Any

from app.models.smud_issue import PowerTheftReport, StepResult
from app.services import territory
from app.services.seed_data import load_json
from app.services.smud.issue_report_types import (
    is_skip,
    normalize,
    parse_email,
    parse_phone,
    smart_title,
)

STEPS = (
    "incident_date",
    "offender_name",
    "address_line1",
    "address_line2",
    "city",
    "zip_code",
    "location_type",
    "incident_description",
    "contact_permission",
    "preferred_contact_method",
    "reporter_contact",
    "confirm",
)
CONTACT_STEPS = ("preferred_contact_method", "reporter_contact")  # only when permission is yes
MIN_DESCRIPTION = 10
DATE_OPTIONS_KEY = "_date_options"  # scratch: the two readings of an ambiguous date

LABELS = {
    "incident_date": "When you noticed it",
    "offender_name": "Person involved",
    "address_line1": "Street address",
    "address_line2": "Apartment or unit",
    "city": "City",
    "zip_code": "ZIP code",
    "location_type": "Home or business",
    "incident_description": "What you saw",
    "contact_permission": "OK to contact you",
    "preferred_contact_method": "Best way to reach you",
    "reporter_contact": "Your contact",
}

# Plain-language ways people say "please don't contact me" (data/README.md: kept in Python).
NO_CONTACT_PHRASES = (
    "no contact",
    "don't contact",
    "dont contact",
    "do not contact",
    "don't call",
    "do not call",
    "no callback",
    "anonymous",
    "prefer not to be contacted",
    "rather not",
)
RELATIVE_DAYS = {
    "today": 0,
    "this morning": 0,
    "tonight": 0,
    "yesterday": 1,
    "day before yesterday": 2,
    "the day before yesterday": 2,
    "last week": 7,
    "a week ago": 7,
}
SLASH_DATE = re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b")
DAYS_AGO = re.compile(r"\b(\d{1,3}|a|one|two|three)\s+(day|week)s?\s+ago\b")
WORD_NUMBERS = {"a": 1, "one": 1, "two": 2, "three": 3}
MONTH_DAY = re.compile(r"\b([a-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s*(\d{4}))?\b")
DAY_MONTH = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?([a-z]{3,9})(?:,?\s*(\d{4}))?\b")


def _schema() -> dict[str, Any]:
    return load_json("smud/power_theft_schema.json")


# ---------- dates ----------


def _month_number(name: str) -> int:
    """1-12 for a month name or 3-letter abbreviation ("Mar"), else 0."""
    name = name.lower()
    for number, month in enumerate(_schema()["months"], start=1):
        if month.lower() == name or (len(name) >= 3 and month.lower().startswith(name)):
            return number
    return 0


def _relative_date(norm: str, today: date) -> date | None:
    for phrase, days in RELATIVE_DAYS.items():
        if norm == phrase or norm.startswith(phrase + " "):
            return today - timedelta(days=days)
    match = DAYS_AGO.search(norm)
    if match:
        count = WORD_NUMBERS.get(match.group(1)) or int(match.group(1))
        days = count * (7 if match.group(2) == "week" else 1)
        return today - timedelta(days=days)
    return None


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def parse_incident_date(text: str, today: date | None = None) -> tuple[list[date], str]:
    """Read a date from natural language.

    Returns (candidates, problem). One candidate = clear date. Two = ambiguous
    ("02/03/2016" could be Feb 3 or Mar 2), so the chat asks which one. No candidates
    means we could not read it; `problem` then explains why in plain words.
    """
    today = today or date.today()
    norm = normalize(text)
    relative = _relative_date(norm, today)
    if relative:
        return _check_bounds([relative], today)  # "999 weeks ago" must respect the min year
    candidates = _slash_candidates(norm, today) or _named_month_candidates(norm, today)
    if not candidates:
        return [], "I didn't catch that date. Try something like yesterday or March 5, 2026."
    return _check_bounds(candidates, today)


def _slash_candidates(norm: str, today: date) -> list[date]:
    match = SLASH_DATE.search(norm)
    if not match:
        return []
    first, second, year = (int(part) for part in match.groups())
    if year < 100:
        # "3/5/99" means 1999, not 2099: a 2-digit year is never in the future.
        year = 2000 + year if 2000 + year <= today.year else 1900 + year
    readings = [_safe_date(year, first, second)]  # US order (month/day) first
    if first != second and first <= 12 and second <= 12:
        readings.append(_safe_date(year, second, first))  # both parts could be the month
    return [reading for reading in readings if reading]


def _named_month_candidates(norm: str, today: date) -> list[date]:
    for pattern, month_group, day_group in ((MONTH_DAY, 1, 2), (DAY_MONTH, 2, 1)):
        for match in pattern.finditer(norm):
            month = _month_number(match.group(month_group))
            if not month:
                continue
            year = int(match.group(3)) if match.group(3) else today.year
            found = _safe_date(year, month, int(match.group(day_group)))
            if found and not match.group(3) and found > today:
                found = _safe_date(year - 1, month, found.day)  # "Dec 20" said in January
            return [found] if found else []
    return []


def _check_bounds(candidates: list[date], today: date) -> tuple[list[date], str]:
    schema = _schema()
    low, high = schema["minIncidentYear"], schema["maxIncidentYear"]
    in_range = [d for d in candidates if low <= d.year <= high]
    if not in_range:
        return [], f"Please pick a date from {low} or later."
    past = [d for d in in_range if d <= today]
    if not past:
        return [], "That date is in the future. When did you first notice it?"
    return past, ""


def friendly_date(value: date) -> str:
    return f"{value:%B} {value.day}, {value.year}"


# ---------- addresses ----------


def parse_one_line_address(text: str) -> dict[str, str]:
    """Split "4041 Iron Bird Dr, Folsom, CA 95630" into street, city and ZIP when present."""
    result: dict[str, str] = {}
    zip_code = territory.extract_zip(text)
    if zip_code:
        result["zip_code"] = zip_code
    rest = re.sub(r",?\s*(?:ca|california)?\s*\d{5}(?:-\d{4})?\s*$", "", text.strip(), flags=re.I)
    parts = [part.strip(" .") for part in rest.split(",") if part.strip(" .")]
    if parts and re.match(r"^\d+\s+\S", parts[0]):
        result["address_line1"] = parts[0]
    city = parts[-1] if len(parts) >= 2 else ""
    if city and not re.search(r"\d", city):
        result["city"] = smart_title(city)
    return result


# ---------- step answers ----------


def apply_answer(fields: dict[str, Any], step: str, text: str) -> StepResult:
    handler = _HANDLERS.get(step)
    if handler is None:
        return StepResult(ok=False, message="Sorry, I lost my place. Please press Start over.")
    return handler(fields, text)


def _incident_date(fields: dict[str, Any], text: str) -> StepResult:
    pending = fields.get(DATE_OPTIONS_KEY, [])  # two readings offered last turn, if any
    picked = _pick_offered_date(text, pending)
    candidates, problem = ([picked], "") if picked else parse_incident_date(text)
    if len(candidates) > 1:
        fields[DATE_OPTIONS_KEY] = [d.isoformat() for d in candidates]
        return StepResult(
            ok=False,
            message="Just to be sure, which date did you mean?",
            choices=_date_choices(candidates),
        )
    if not candidates:
        # Keep the two date chips on screen if we were in the middle of asking.
        offered = [date.fromisoformat(value) for value in pending]
        return StepResult(ok=False, message=problem, choices=_date_choices(offered))
    fields.pop(DATE_OPTIONS_KEY, None)
    fields["incident_date"] = candidates[0].strftime("%m/%d/%Y")
    return StepResult(ok=True)


def _date_choices(dates: list[date]) -> list[tuple[str, str]]:
    return [(friendly_date(d), friendly_date(d)) for d in dates]


def _pick_offered_date(text: str, offered: list[str]) -> date | None:
    """Understand "the first one" / "second" after we offered two dates."""
    if len(offered) != 2:
        return None
    words = set(re.findall(r"[a-z0-9]+", normalize(text)))
    if words & {"first", "1st", "former"} or normalize(text) in {"1", "one"}:
        return date.fromisoformat(offered[0])
    if words & {"second", "2nd", "latter", "other"} or normalize(text) in {"2", "two"}:
        return date.fromisoformat(offered[1])
    return None


def _offender_name(fields: dict[str, Any], text: str) -> StepResult:
    fields["offender_name"] = "unknown" if is_skip(text) else text.strip()
    return StepResult(ok=True)


def _address_line1(fields: dict[str, Any], text: str) -> StepResult:
    parsed = parse_one_line_address(text)
    # Only the city part is checked against excluded cities, never the street name.
    in_area = territory.check_location(parsed.get("zip_code", ""), city=parsed.get("city", ""))
    if "zip_code" in parsed and not in_area.in_territory:
        return StepResult(ok=False, message=_not_in_area_message())
    street = parsed.get("address_line1") or text.split(",")[0].strip()
    if not re.search(r"\d", street) or len(street) < 4:
        return StepResult(ok=False, message="I need a street address, like 4041 Iron Bird Drive.")
    fields["address_line1"] = street
    # A one-line paste also answers city and ZIP, so those are not asked again (AC3).
    for key in ("city", "zip_code"):
        if key in parsed:
            fields[key] = parsed[key]
    if "city" in parsed and "zip_code" in parsed:
        fields.setdefault("address_line2", "")  # a full paste rarely leaves out the unit
    return StepResult(ok=True)


def _address_line2(fields: dict[str, Any], text: str) -> StepResult:
    fields["address_line2"] = "" if is_skip(text) else text.strip()
    return StepResult(ok=True)


def _city(fields: dict[str, Any], text: str) -> StepResult:
    zip_code = territory.extract_zip(text)
    city = re.sub(r"\d{5}(-\d{4})?|,|\bca\b", " ", text, flags=re.I).strip()
    if len(city) < 2 or re.search(r"\d", city):
        return StepResult(ok=False, message="Which city is that in?")
    if zip_code and not territory.check_location(zip_code, city=city).in_territory:
        return StepResult(ok=False, message=_not_in_area_message())
    fields["city"] = smart_title(city)
    if zip_code:
        fields["zip_code"] = zip_code
    return StepResult(ok=True)


def _zip_code(fields: dict[str, Any], text: str) -> StepResult:
    zip_code = territory.extract_zip(text)
    if not zip_code:
        return StepResult(ok=False, message="I didn't catch that ZIP. Is it 5 digits, like 95814?")
    # Check the city too: the territory rules reject some city names even with a good ZIP.
    check = territory.check_location(zip_code, city=fields.get("city", ""))
    if not check.in_territory:
        return StepResult(ok=False, message=_not_in_area_message())
    fields["zip_code"] = zip_code
    return StepResult(ok=True)


def _location_type(fields: dict[str, Any], text: str) -> StepResult:
    norm = normalize(text)
    found = [kind for kind in _schema()["locationTypes"] if kind in norm]
    if norm in {"house", "residence", "apartment"}:
        found = ["home"]
    if len(found) != 1:
        return StepResult(ok=False, message="Is it a home or a business? Tap one.")
    fields["location_type"] = found[0]
    return StepResult(ok=True)


def _incident_description(fields: dict[str, Any], text: str) -> StepResult:
    if len(text.strip()) < MIN_DESCRIPTION:
        return StepResult(ok=False, message="Could you add a little more about what you saw?")
    fields["incident_description"] = text.strip()
    return StepResult(ok=True)


def _contact_permission(fields: dict[str, Any], text: str) -> StepResult:
    norm = normalize(text)
    if any(phrase in norm for phrase in NO_CONTACT_PHRASES) or norm in {"no", "n", "nope"}:
        fields["contact_permission"] = "no"
        for step in CONTACT_STEPS:  # "no contact" goes straight to confirm (AC2)
            fields.pop(step, None)
        return StepResult(ok=True)
    if norm in {"yes", "y", "yeah", "sure", "ok", "okay"} or norm.startswith("yes"):
        fields["contact_permission"] = "yes"
        _fill_contact_from_text(fields, text)
        return StepResult(ok=True)
    if parse_phone(text) or parse_email(text):  # they just gave us a way to reach them
        fields["contact_permission"] = "yes"
        _fill_contact_from_text(fields, text)
        return StepResult(ok=True)
    return StepResult(ok=False, message="Is it OK for SMUD to contact you? Tap Yes or No.")


def _fill_contact_from_text(fields: dict[str, Any], text: str) -> None:
    if phone := parse_phone(text):
        fields.update(preferred_contact_method="phone", reporter_contact=phone)
    elif email := parse_email(text):
        fields.update(preferred_contact_method="email", reporter_contact=email)


def _preferred_contact_method(fields: dict[str, Any], text: str) -> StepResult:
    norm = normalize(text)
    if any(phrase in norm for phrase in NO_CONTACT_PHRASES):
        return _contact_permission(fields, "no contact")
    if parse_phone(text) or parse_email(text):
        _fill_contact_from_text(fields, text)
        return StepResult(ok=True)
    methods = [method for method in _schema()["preferredContactMethods"] if method in norm]
    if norm in {"call", "text", "call me"}:
        methods = ["phone"]
    if len(methods) != 1:
        return StepResult(ok=False, message="Phone or email? Tap one.")
    fields["preferred_contact_method"] = methods[0]
    return StepResult(ok=True)


def _reporter_contact(fields: dict[str, Any], text: str) -> StepResult:
    if any(phrase in normalize(text) for phrase in NO_CONTACT_PHRASES):
        return _contact_permission(fields, "no contact")
    if fields.get("preferred_contact_method") == "email":
        value = parse_email(text)
        hint = "That email doesn't look right. Could you type it again?"
    else:
        value = parse_phone(text)
        hint = "I didn't catch that number. Try 916-555-1234."
    if not value:
        return StepResult(ok=False, message=hint)
    fields["reporter_contact"] = value
    return StepResult(ok=True)


_HANDLERS = {
    "incident_date": _incident_date,
    "offender_name": _offender_name,
    "address_line1": _address_line1,
    "address_line2": _address_line2,
    "city": _city,
    "zip_code": _zip_code,
    "location_type": _location_type,
    "incident_description": _incident_description,
    "contact_permission": _contact_permission,
    "preferred_contact_method": _preferred_contact_method,
    "reporter_contact": _reporter_contact,
}


def _not_in_area_message() -> str:
    return (
        f"{territory.OUT_OF_AREA_MESSAGE} You can check an address here: "
        f"{territory.official_lookup_url()}"
    )


def extract_ahead(fields: dict[str, Any], text: str) -> None:
    """Power theft answers are free text, so we don't guess later steps.

    Kept so the chat can treat both flows the same way.
    """


# ---------- questions ----------


def _needed(fields: dict[str, Any], step: str) -> bool:
    """Contact details are asked only when the customer agreed to be contacted."""
    if step in CONTACT_STEPS:
        return fields.get("contact_permission") == "yes"
    return step != "confirm"


def next_step(fields: dict[str, Any]) -> str:
    return next((s for s in STEPS if _needed(fields, s) and s not in fields), "confirm")


def progress(step: str) -> str:
    return f"Step {STEPS.index(step) + 1} of ~{len(STEPS)}"


def question(fields: dict[str, Any], step: str) -> tuple[str, list[tuple[str, str]], bool]:
    schema = _schema()
    if step == "incident_date":
        return "When did you first notice it? A rough date is fine, like yesterday.", [], False
    if step == "offender_name":
        return "Do you know who is involved?", [("I don't know", "skip")], False
    if step == "address_line1":
        return "What's the address where it's happening?", [], False
    if step == "address_line2":
        return "Is there an apartment or unit number?", [("No unit", "skip")], False
    if step == "city":
        return "Which city is that in?", [], False
    if step == "zip_code":
        return "What's the ZIP code?", [], False
    if step == "location_type":
        return "Is it a home or a business?", _titled(schema["locationTypes"]), False
    if step == "incident_description":
        return "What did you see? A sentence or two is plenty.", [], False
    if step == "contact_permission":
        return (
            "Is it OK if SMUD contacts you about this?",
            [("Yes", "yes"), ("No, please don't contact me", "no")],
            False,
        )
    if step == "preferred_contact_method":
        return "What's the best way to reach you?", _titled(
            schema["preferredContactMethods"]
        ), False
    if step == "reporter_contact":
        if fields.get("preferred_contact_method") == "email":
            return "What's your email address?", [], False
        return "What's your phone number?", [], False
    return "Please check your report.", [], False


def _titled(values: list[str]) -> list[tuple[str, str]]:
    return [(value.title(), value) for value in values]


# ---------- summary and report ----------


def display_value(fields: dict[str, Any], step: str) -> str:
    value = fields.get(step)
    if step == "incident_date" and value:
        month, day, year = (int(part) for part in value.split("/"))
        return friendly_date(date(year, month, day))
    if step == "offender_name" and value == "unknown":
        return "Not known"
    if step in {"location_type", "contact_permission", "preferred_contact_method"} and value:
        return str(value).title()
    return str(value) if value else "Skipped"


def summary_rows(fields: dict[str, Any]) -> list[tuple[str, str]]:
    return [
        (LABELS[step], display_value(fields, step))
        for step in STEPS
        if step in LABELS and _needed(fields, step)
    ]


def change_choices() -> list[tuple[str, str]]:
    return [(LABELS[step], step) for step in STEPS if step in LABELS and step not in CONTACT_STEPS]


def forget(fields: dict[str, Any], step: str) -> None:
    fields.pop(step, None)
    if step == "contact_permission":
        for contact_step in CONTACT_STEPS:
            fields.pop(contact_step, None)


def build_report(fields: dict[str, Any]) -> PowerTheftReport:
    agreed = fields["contact_permission"] == "yes"
    return PowerTheftReport(
        incident_date=fields["incident_date"],
        offender_name=fields.get("offender_name") or "unknown",
        address_line1=fields["address_line1"],
        address_line2=fields.get("address_line2", ""),
        city=fields["city"],
        zip_code=fields["zip_code"],
        location_type=fields["location_type"],
        incident_description=fields["incident_description"],
        contact_permission=fields["contact_permission"],
        preferred_contact_method=fields.get("preferred_contact_method") if agreed else None,
        reporter_contact=fields.get("reporter_contact") if agreed else None,
    )
