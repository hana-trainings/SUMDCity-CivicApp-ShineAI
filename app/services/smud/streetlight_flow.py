"""Dark street light flow (SMUD-303, source spec 6.3.3).

The chat asks one question per step, in the order of STEPS. Each answer is stored in
ChatState.fields under the step name; a step is "done" once its key exists, even when
the customer skipped it, so a step is never asked twice (AC4).

Choices (light types, problems, cities, locations) come from dark_streetlight_schema.json.
The nicknames and phrase lists below are language helpers, kept here with their tests.
"""

import re
from typing import Any

from app.models.smud_issue import PHONE_PLACEHOLDER, StepResult, StreetlightReport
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
    "light_type",
    "ud_number",
    "problem_types",
    "city_zip",
    "address",
    "cross_streets",
    "property_type",
    "property_location",
    "contact_name",
    "phone_number",
    "email",
    "additional_comments",
    "confirm",
)
MAX_COMMENT_LENGTH = 250

# Friendly labels for the confirm card and "Change something" chips (never field names).
LABELS = {
    "light_type": "Light type",
    "ud_number": "Pole number",
    "problem_types": "Problem",
    "city_zip": "City and ZIP",
    "address": "Address",
    "cross_streets": "Cross streets",
    "property_type": "Property",
    "property_location": "Where on the property",
    "contact_name": "Your name",
    "phone_number": "Phone",
    "email": "Email",
    "additional_comments": "Extra details",
}

LIGHT_TYPE_ALIASES = {
    "cobra": "Cobra cut-off",
    "cut-off": "Cobra cut-off",
    "cutoff": "Cobra cut-off",
    "cut off": "Cobra cut-off",
    "globe": "Drop globe",
    "nightlight": "Night light",
    "historical": "Historical post",
    "historic": "Historical post",
    "colonial": "Colonial post",
    "footing": "Pole footing",
}
PROBLEM_ALIASES = {
    "burnt out": "Burned out",
    "not working": "Burned out",
    "out": "Burned out",
    "dark": "Burned out",
    "dead": "Burned out",
    "flicker": "Turns on and off repeatedly",
    "on and off": "Turns on and off repeatedly",
    "cycling": "Turns on and off repeatedly",
    "always on": "On 24 hours a day",
    "24 hours": "On 24 hours a day",
    "all day": "On 24 hours a day",
    "during the day": "On 24 hours a day",
    "broken glass": "Broken glassware",
    "glass": "Broken glassware",
}
SUFFIX_ALIASES = {
    "st": "Street", "ave": "Avenue", "av": "Avenue", "blvd": "Boulevard", "dr": "Drive",
    "rd": "Road", "ln": "Lane", "ct": "Court", "cir": "Circle", "pl": "Place", "pkwy": "Parkway",
    "hwy": "Highway", "ter": "Terrace", "trl": "Trail", "sq": "Square", "plz": "Plaza",
    "expy": "Expressway", "xing": "Crossing", "pt": "Point", "vlg": "Village",
}
LOCATION_ALIASES = {
    "back yard": "Backyard",
    "drive way": "DriveWay",
    "front yard": "Frontyard",
    "side yard": "Sideyard",
    "parking": "Parking Lot",
    "free way": "FreeWay",
    "highway": "FreeWay",
}
NAME_PREFIX = re.compile(r"^(?:my name is|my name's|i am|i'm|it's|this is|name:?)\s+", re.I)
UD_PATTERN = re.compile(r"\b(?:ud|pole)\s*(?:number|no\.?|#)?\s*(?:is\s*)?#?\s*(\d{4,8})\b", re.I)
HOUSE_START = re.compile(r"^\s*(?:address:?|at|near)?\s*(\d{1,6}[A-Za-z]?)\s+(.+)$", re.I)


def _schema() -> dict[str, Any]:
    return load_json("smud/dark_streetlight_schema.json")


# ---------- matching helpers ----------


def _has_phrase(norm: str, phrase: str) -> bool:
    """Whole-word match that also allows simple endings ("flickers", "flickering")."""
    pattern = r"\b" + re.escape(phrase.lower()) + r"(?:s|es|ing|ed)?\b"
    return re.search(pattern, norm) is not None


def _match_option(text: str, options: list[str], aliases: dict[str, str]) -> str | None:
    """Exact option, then an option named inside the text, then a nickname.

    Whole words only, so "that" never matches the "Hat" light type. A nickname only
    counts when it points to one of `options` (private and public locations differ).
    """
    norm = normalize(text)
    if not norm:
        return None
    for option in options:
        if norm == option.lower():
            return option
    for option in options:
        if _has_phrase(norm, option):
            return option
    for alias, option in aliases.items():
        if option in options and _has_phrase(norm, alias):
            return option
    return None


def match_light_type(text: str) -> str | None:
    return _match_option(text, _schema()["lightTypes"], LIGHT_TYPE_ALIASES)


def match_problem_types(text: str) -> list[str]:
    """One or more problems, e.g. "Burned out, Broken glassware" (multi-select chips).

    We look for every option and nickname in the whole text instead of splitting on
    "and", because "Turns on and off repeatedly" itself contains "and".
    """
    norm = normalize(text)
    options = _schema()["problemTypes"]
    found = {option for option in options if _has_phrase(norm, option)}
    found |= {option for alias, option in PROBLEM_ALIASES.items() if _has_phrase(norm, alias)}
    return [option for option in options if option in found]  # keep the schema order


def city_zip_choices() -> list[str]:
    """City chips: the seed list filtered by the territory check (so no Roseville)."""
    return territory.filter_city_zip_choices(_schema()["cityZips"])


def match_city_zip(text: str) -> tuple[str | None, str]:
    """Find a "City - ZIP" choice. Returns (choice, soft message when no single match)."""
    choices = city_zip_choices()
    zip_code = territory.extract_zip(text)
    city_words = normalize(re.sub(r"\d{5}(-\d{4})?|\bca\b|,|-", " ", text, flags=re.I))
    if zip_code:
        # Only the city words are checked against excluded cities (never a street name).
        if not territory.check_location(zip_code, city=city_words).in_territory:
            return None, _not_in_area_message()
        by_zip = [choice for choice in choices if choice.endswith(f" - {zip_code}")]
        if not by_zip:
            return None, "I don't have that ZIP on SMUD's street light list. Is it one of these?"
        named = [choice for choice in by_zip if city_words and city_words in choice.lower()]
        return (named or by_zip)[0], ""
    if not city_words:
        return None, "I didn't catch the city. Is it Sacramento 95814, for example?"
    by_city = [choice for choice in choices if choice.split(" - ")[0].lower() == city_words]
    if len(by_city) == 1:
        return by_city[0], ""
    if len(by_city) > 1:
        return None, f"{by_city[0].split(' - ')[0]} has a few ZIP codes. Which one is it?"
    if _is_excluded_city(city_words):
        return None, _not_in_area_message()
    return None, "I didn't catch that city. Is it Sacramento 95814, for example?"


def _is_excluded_city(city_words: str) -> bool:
    """A city the seed lists but the territory check rejects, like Roseville."""
    return any(
        choice.lower().startswith(city_words + " -") for choice in _schema()["cityZips"]
    ) and not any(choice.lower().startswith(city_words + " -") for choice in city_zip_choices())


def _not_in_area_message() -> str:
    """Soft out-of-territory reply with SMUD's own address lookup (doc 02 S3)."""
    return (
        f"{territory.OUT_OF_AREA_MESSAGE} You can check an address here: "
        f"{territory.official_lookup_url()}"
    )


def _match_suffix(word: str) -> str | None:
    norm = normalize(word).strip(".")
    for suffix in _schema()["streetSuffixes"]:
        if norm == suffix.lower():
            return suffix
    return SUFFIX_ALIASES.get(norm)


def parse_address(text: str, *, need_suffix: bool = False) -> dict[str, str] | None:
    """Split "4512 Hedgerow Dr, Folsom, CA 95630" into house number, street and suffix.

    Only the part before the first comma is the street. Without a known suffix the
    street keeps all its words and the suffix is "None" (a value in the schema), unless
    need_suffix is True (used when scanning a longer sentence for an address).
    """
    street_part = (text or "").split(",")[0].strip()
    match = HOUSE_START.match(street_part)
    if not match:
        return None
    house, rest = match.group(1), match.group(2).strip(" .")
    rest = re.sub(r"\s+\d{5}(-\d{4})?$", "", rest)  # "123 Main St 95814" without a comma
    words = rest.split()
    suffix_at = next((i for i in range(len(words) - 1, 0, -1) if _match_suffix(words[i])), None)
    if suffix_at is not None:
        street, suffix = " ".join(words[:suffix_at]), _match_suffix(words[suffix_at]) or "None"
    elif need_suffix or not words:
        return None
    else:
        street, suffix = rest, "None"
    street = smart_title(street)  # "hedgerow" -> "Hedgerow", but "21st" stays "21st"
    return {"house_number": house, "street_name": street, "street_suffix": suffix}


def find_address_in_sentence(text: str) -> dict[str, str] | None:
    """Look for "<number> <street> <suffix>" anywhere in a longer message."""
    for match in re.finditer(r"\b\d{1,6}[A-Za-z]?\s+[A-Za-z]", text or ""):
        parsed = parse_address(text[match.start():], need_suffix=True)
        if parsed:
            return parsed
    return None


def match_property_type(text: str) -> str | None:
    norm = normalize(text)
    if "private" in norm:
        return "private"
    if "public" in norm:
        return "public"
    return None


def location_choices(property_type: str) -> list[str]:
    key = "privatePropertyLocations" if property_type == "private" else "publicPropertyLocations"
    return _schema()[key]


def parse_name(text: str) -> str | None:
    name = NAME_PREFIX.sub("", (text or "").strip()).strip(" .!")
    if not name or not re.search(r"[A-Za-z]", name) or len(name) > 80:
        return None
    return smart_title(name)


# ---------- step answers ----------


def apply_answer(fields: dict[str, Any], step: str, text: str) -> StepResult:
    """Store the answer for `step` in fields. ok=False carries a soft correction."""
    handler = _HANDLERS.get(step)
    if handler is None:
        return StepResult(ok=False, message="Sorry, I lost my place. Please press Start over.")
    return handler(fields, text)


def _light_type(fields: dict[str, Any], text: str) -> StepResult:
    value = match_light_type(text)
    if not value:
        return StepResult(ok=False, message="I didn't catch the light type. Tap the closest match.")
    fields["light_type"] = value
    return StepResult(ok=True)


def _ud_number(fields: dict[str, Any], text: str) -> StepResult:
    labeled = UD_PATTERN.search(text)
    digits = re.sub(r"\D", "", text)
    if labeled:
        fields["ud_number"] = labeled.group(1)
    elif 4 <= len(digits) <= 8 and len(digits) == len(re.sub(r"[\s#-]", "", text)):
        fields["ud_number"] = digits
    elif is_skip(text):
        fields["ud_number"] = "unknown"  # skipping is fine; the pole number is optional
    else:
        return StepResult(
            ok=False, message="Pole numbers are usually 4 to 8 digits. Type it, or tap Skip."
        )
    return StepResult(ok=True)


def _problem_types(fields: dict[str, Any], text: str) -> StepResult:
    found = match_problem_types(text)
    if not found:
        return StepResult(ok=False, message="I didn't catch what's wrong. Tap all that apply.")
    fields["problem_types"] = found
    return StepResult(ok=True)


def _city_zip(fields: dict[str, Any], text: str) -> StepResult:
    address = find_address_in_sentence(text)
    # For a pasted full address, read the city only from the part after the street.
    value, message = match_city_zip(_location_after_street(text) if address else text)
    if not value:
        # "Sacramento" alone: offer just that city's ZIP chips instead of the whole list.
        city = normalize(text)
        same_city = [c for c in city_zip_choices() if c.split(" - ")[0].lower() == city]
        return StepResult(ok=False, message=message, choices=_same(same_city))
    fields["city_zip"] = value
    # A full address typed here also answers the address question (AC3).
    if "address" not in fields and address:
        fields["address"] = address
    return StepResult(ok=True)


def _address(fields: dict[str, Any], text: str) -> StepResult:
    parsed = parse_address(text) or find_address_in_sentence(text)
    if not parsed:
        return StepResult(
            ok=False,
            message="I need a house number and street, like 5005 Windplay Drive.",
        )
    if territory.extract_zip(text):
        city_zip, message = match_city_zip(_location_after_street(text))
        if message == _not_in_area_message():
            return StepResult(ok=False, message=message)
        if city_zip:
            fields["city_zip"] = city_zip  # the pasted ZIP is the most precise answer
    fields["address"] = parsed
    return StepResult(ok=True)


def _location_after_street(text: str) -> str:
    """The "City, CA ZIP" part of a pasted address, so a street like "Roseville Rd" is
    never mistaken for the city. Without commas we only trust the ZIP."""
    parts = text.split(",", 1)
    return parts[1] if len(parts) == 2 else (territory.extract_zip(text) or "")


def _cross_streets(fields: dict[str, Any], text: str) -> StepResult:
    if is_skip(text):
        fields["cross_streets"] = ""
        return StepResult(ok=True)
    cleaned = re.sub(r"^(?:between|at|near|corner of)\s+", "", text.strip(), flags=re.I)
    if len(cleaned) < 2:
        return StepResult(ok=False, message="Which two streets is it between? Or tap Skip.")
    fields["cross_streets"] = cleaned.strip(" .")
    return StepResult(ok=True)


def _property_type(fields: dict[str, Any], text: str) -> StepResult:
    value = match_property_type(text)
    if not value:
        return StepResult(ok=False, message="Is it private or public property? Tap one.")
    if fields.get("property_type") != value:
        fields.pop("property_location", None)  # locations differ between private and public
    fields["property_type"] = value
    return StepResult(ok=True)


def _property_location(fields: dict[str, Any], text: str) -> StepResult:
    value = _match_option(text, location_choices(fields.get("property_type", "")), LOCATION_ALIASES)
    if not value:
        return StepResult(ok=False, message="I didn't catch where. Tap the closest match.")
    fields["property_location"] = value
    return StepResult(ok=True)


def _contact_name(fields: dict[str, Any], text: str) -> StepResult:
    name = parse_name(text)
    if not name:
        return StepResult(ok=False, message="What name should SMUD use for this report?")
    fields["contact_name"] = name
    return StepResult(ok=True)


def _phone_number(fields: dict[str, Any], text: str) -> StepResult:
    phone = parse_phone(text)
    if phone:
        fields["phone_number"] = phone
    elif is_skip(text) or "no phone" in normalize(text) or "no contact" in normalize(text):
        fields["phone_number"] = PHONE_PLACEHOLDER  # declined: placeholder, never re-asked
    else:
        return StepResult(
            ok=False, message="I didn't catch that number. Try 916-555-1234, or tap Skip."
        )
    return StepResult(ok=True)


def _email(fields: dict[str, Any], text: str) -> StepResult:
    email = parse_email(text)
    if email:
        fields["email"] = email
    elif is_skip(text):
        fields["email"] = ""
    else:
        return StepResult(ok=False, message="That email doesn't look right. Try again, or Skip.")
    return StepResult(ok=True)


def _additional_comments(fields: dict[str, Any], text: str) -> StepResult:
    if is_skip(text) and len(text) < 30:
        fields["additional_comments"] = ""
        return StepResult(ok=True)
    if len(text.strip()) > MAX_COMMENT_LENGTH:
        return StepResult(ok=False, message="Please keep extra details under 250 characters.")
    fields["additional_comments"] = text.strip()
    return StepResult(ok=True)


_HANDLERS = {
    "light_type": _light_type,
    "ud_number": _ud_number,
    "problem_types": _problem_types,
    "city_zip": _city_zip,
    "address": _address,
    "cross_streets": _cross_streets,
    "property_type": _property_type,
    "property_location": _property_location,
    "contact_name": _contact_name,
    "phone_number": _phone_number,
    "email": _email,
    "additional_comments": _additional_comments,
}


def extract_ahead(fields: dict[str, Any], text: str) -> None:
    """Fill later steps from a rich message, e.g. "Light out at 4512 Hedgerow Dr, Folsom 95630".

    Only clear, labeled patterns are used, so a guess never skips a question by mistake.
    An address with an out-of-area ZIP is ignored here; the address step will explain.
    """
    if "address" not in fields:
        address = find_address_in_sentence(text)
        city_zip, message = (None, "")
        if territory.extract_zip(text):
            city_zip, message = match_city_zip(_location_after_street(text))
        if address and message != _not_in_area_message():
            fields["address"] = address
            if city_zip and "city_zip" not in fields:
                fields["city_zip"] = city_zip
    if "ud_number" not in fields and (labeled := UD_PATTERN.search(text)):
        fields["ud_number"] = labeled.group(1)
    if "phone_number" not in fields and (phone := parse_phone(text)):
        fields["phone_number"] = phone
    if "email" not in fields and (email := parse_email(text)):
        fields["email"] = email


# ---------- questions ----------


def next_step(fields: dict[str, Any]) -> str:
    """First step without an answer (or "confirm" when everything is answered)."""
    return next((step for step in STEPS if step != "confirm" and step not in fields), "confirm")


def progress(step: str) -> str:
    return f"Step {STEPS.index(step) + 1} of ~{len(STEPS)}"


def question(fields: dict[str, Any], step: str) -> tuple[str, list[tuple[str, str]], bool]:
    """(question text, chip (label, value) pairs, multi_select) for one step."""
    schema = _schema()
    skip = [("Skip", "skip")]
    if step == "light_type":
        return "Which of these looks most like the light?", _same(schema["lightTypes"]), False
    if step == "ud_number":
        return (
            "Do you see a pole number? It's a 4 to 8 digit tag on the pole.",
            [("Skip, I can't see one", "skip")],
            False,
        )
    if step == "problem_types":
        return "What's wrong with the light? Pick all that apply.", _same(
            schema["problemTypes"]
        ), True
    if step == "city_zip":
        return "Which city and ZIP is the light in?", _same(city_zip_choices()), False
    if step == "address":
        return "What's the closest street address? For example, 5005 Windplay Drive.", [], False
    if step == "cross_streets":
        return "What are the nearest cross streets?", skip, False
    if step == "property_type":
        return (
            "Is the light on private or public property?",
            [("Private property", "private"), ("Public property", "public")],
            False,
        )
    if step == "property_location":
        place = "private" if fields.get("property_type") == "private" else "public"
        return (
            f"Where on the {place} property is it?",
            _same(location_choices(fields.get("property_type", ""))),
            False,
        )
    if step == "contact_name":
        return "What's your name?", [], False
    if step == "phone_number":
        return "What's a good phone number in case SMUD has questions?", skip, False
    if step == "email":
        return "Want updates by email? Type your email address.", skip, False
    if step == "additional_comments":
        return "Anything else SMUD should know?", skip, False
    return "Please check your report.", [], False


def _same(options: list[str]) -> list[tuple[str, str]]:
    return [(option, option) for option in options]


# ---------- summary and report ----------


def display_value(fields: dict[str, Any], step: str) -> str:
    """Friendly text for one answer on the confirm card."""
    value = fields.get(step)
    if step == "address" and isinstance(value, dict):
        suffix = "" if value["street_suffix"] == "None" else value["street_suffix"]
        return " ".join(p for p in (value["house_number"], value["street_name"], suffix) if p)
    if step == "problem_types":
        return ", ".join(value or [])
    if step == "property_type":
        return f"{str(value).title()} property"
    if step == "ud_number" and value == "unknown":
        return "Skipped"
    if step == "phone_number" and value == PHONE_PLACEHOLDER:
        return "Skipped"
    return str(value) if value else "Skipped"


def summary_rows(fields: dict[str, Any]) -> list[tuple[str, str]]:
    return [(LABELS[step], display_value(fields, step)) for step in STEPS if step in LABELS]


def change_choices() -> list[tuple[str, str]]:
    return [(LABELS[step], step) for step in STEPS if step in LABELS]


def forget(fields: dict[str, Any], step: str) -> None:
    """Clear one answer so it is asked again ("Change something")."""
    fields.pop(step, None)
    if step == "property_type":
        fields.pop("property_location", None)


def build_report(fields: dict[str, Any]) -> StreetlightReport:
    address = fields["address"]
    return StreetlightReport(
        light_type=fields["light_type"],
        ud_number=fields.get("ud_number") or "unknown",
        problem_types=fields["problem_types"],
        city_zip=fields["city_zip"],
        house_number=address["house_number"],
        street_name=address["street_name"],
        street_suffix=address["street_suffix"],
        cross_streets=fields.get("cross_streets", ""),
        property_type=fields["property_type"],
        property_location=fields["property_location"],
        contact_name=fields["contact_name"],
        phone_number=fields.get("phone_number") or PHONE_PLACEHOLDER,
        email=fields.get("email", ""),
        additional_comments=fields.get("additional_comments", ""),
    )
