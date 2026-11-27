"""Bill Comparison chat (SMUD-201, SMUD-202, SMUD-203).

The chat collects six details, one question at a time, then shows the comparison:
    bill_amount, kwh_usage, zip_code, housing_type, home_size_sqft, occupants

Rules (regular expressions) do the extraction, so the demo starter works without OpenAI.
The LLM is only a backup extractor when the rules find nothing, and it answers follow-up
questions about a report using ONLY the report's numbers. Every value, from any source,
is checked in Python before it is used (source 7.3).
"""

import json
import re
from typing import Any

from pydantic import ValidationError

from app.models.chat import ChatState, Choice
from app.models.smud_bill import HOUSING_LABELS, BillComparisonInput, HousingType
from app.services import llm, territory
from app.services.smud import bill_comparison, bill_pdf

DEMO_STARTER = "My bill was $145 for 750 kWh, ZIP 95814, single family ~1800 sqft, 4 people."
START_AGAIN = "start again"

# The order in which missing details are asked.
FIELD_ORDER = [
    "bill_amount",
    "kwh_usage",
    "zip_code",
    "housing_type",
    "home_size_sqft",
    "occupants",
]
# Fields where "Not sure" is fine: we use typical values for the housing type instead.
DEFAULTABLE = {"home_size_sqft", "occupants"}

QUESTIONS = {
    "bill_amount": "What was the total on your bill, in dollars?",
    "kwh_usage": "How many kWh did you use that month (it's printed on your bill)?",
    "zip_code": "What's the ZIP code where you get SMUD service?",
    "housing_type": "What kind of home do you live in?",
    "home_size_sqft": "About how big is your home, in square feet?",
    "occupants": "How many people live in your home?",
}

# (lowest, highest, type) for each number we accept.
NUMBER_RANGES: dict[str, tuple[float, float, type]] = {
    "bill_amount": (1, 10_000, float),
    "kwh_usage": (1, 20_000, float),
    "home_size_sqft": (100, 20_000, int),
    "occupants": (1, 20, int),
}

NUMBER = r"(\d[\d,]*(?:\.\d+)?)"
AMOUNT_RE = re.compile(r"\$\s*" + NUMBER + r"|" + NUMBER + r"\s*(?:dollars|bucks)\b", re.I)
KWH_RE = re.compile(NUMBER + r"\s*kwh\b", re.I)
SQFT_RE = re.compile(
    NUMBER + r"\s*(?:sq\.?\s*f(?:ee)?t\.?|sqft|square\s*f(?:ee|oo)t|sf)(?![a-z])", re.I
)
BARE_NUMBER_RE = re.compile(r"^\s*[~$]?\s*" + NUMBER + r"\s*$")
# Questions where a plain number like "750" is a full answer.
BARE_NUMBER_STEPS = {*NUMBER_RANGES, "zip_code"}
ZIP_RE = re.compile(r"\b(\d{5})(?:-\d{4})?\b")
WORD_NUMBERS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}  # fmt: skip
COUNT = r"(\d+|" + "|".join(WORD_NUMBERS) + r")"
OCCUPANT_RES = [
    re.compile(COUNT + r"\s*(?:people|persons|occupants|residents|of us)\b", re.I),
    re.compile(r"\b(?:family|household)\s+of\s+" + COUNT + r"\b", re.I),
]
ALONE_RE = re.compile(r"\b(?:just me|live alone|only me)\b", re.I)
NOT_SURE_RE = re.compile(r"\b(?:not sure|don'?t know|no idea|unsure|skip)\b", re.I)
YES_RE = re.compile(r"^\s*(?:yes|yep|yeah|y|ok|okay|correct|looks (?:right|good))\b", re.I)
NO_RE = re.compile(r"^\s*(?:no|nope|change)\b", re.I)
START_AGAIN_RE = re.compile(r"\b(?:start (?:again|over)|new bill|another bill|new numbers)\b", re.I)

# Checked top to bottom: "townhouse" must win before the plain "a house" rule.
HOUSING_PATTERNS: list[tuple[HousingType, str]] = [
    (HousingType.TOWNHOUSE, r"\btown\s?(?:house|home)s?\b|\brow\s?house\b"),
    (HousingType.CONDO, r"\bcondo(?:minium)?s?\b"),
    (HousingType.MULTIFAMILY, r"\bapartment\b|\bapt\b|\bmulti[\s_-]?family\b|\bduplex\b"),
    (HousingType.SINGLE_FAMILY, r"\bsingle[\s_-]?family\b|\bdetached\b|\ba house\b"),
]

EXTRACT_PROMPT = (
    "You help a SMUD customer compare one electricity bill. From the conversation, extract "
    "only values the customer actually stated: bill_amount (dollars, number), kwh_usage "
    "(number), zip_code (5-digit string), home_size_sqft (integer), occupants (integer), "
    "housing_type (one of single_family, multifamily, condo, townhouse). Never guess. "
    "Keep the reply to one short, friendly sentence suitable for all ages."
)
FOLLOW_UP_PROMPT = (
    "You explain a SMUD bill comparison to a customer. Use ONLY the numbers in the report "
    "data you are given; never invent numbers, rates or programs. Answer in 2 or 3 short, "
    "friendly sentences suitable for all ages. Say these are estimates. If the question is "
    "not about this bill comparison, politely say you can only help with this comparison."
)


# ---------- small helpers ----------


def money(amount: float) -> str:
    """'\\$145.00'. The backslash stops Markdown from reading two $ signs as math."""
    return f"\\${amount:,.2f}"


def markdown_safe(text: str) -> str:
    """Escape bare $ signs in text we did not write (LLM replies)."""
    return re.sub(r"(?<!\\)\$", r"\\$", text)


def _number(raw: str) -> float | None:
    try:
        return float(raw.replace(",", ""))
    except ValueError:
        return None


def clean_field(name: str, value: Any) -> Any | None:
    """Return a valid value for this field, or None. Used for rules, PDF and LLM alike."""
    if name in NUMBER_RANGES:
        low, high, kind = NUMBER_RANGES[name]
        number = _number(str(value))
        if number is None or not low <= number <= high:
            return None
        return int(round(number)) if kind is int else round(number, 2)
    if name == "zip_code":
        digits = re.sub(r"\D", "", str(value))
        return digits if len(digits) == 5 else None
    if name == "housing_type":
        text = str(value).strip().lower()
        return text if text in {h.value for h in HousingType} else None
    return None  # unknown field names are ignored


def housing_choices() -> list[Choice]:
    return [Choice(label=label, value=housing.value) for housing, label in HOUSING_LABELS.items()]


# ---------- rule-based extraction ----------


def _find_occupants(text: str) -> int | None:
    if ALONE_RE.search(text):
        return 1
    for pattern in OCCUPANT_RES:
        match = pattern.search(text)
        if match:
            word = match.group(1).lower()
            return int(word) if word.isdigit() else WORD_NUMBERS[word]
    return None


def _find_housing(text: str) -> str | None:
    stripped = text.strip().lower()
    if clean_field("housing_type", stripped):  # a chip sends the exact value
        return stripped
    for housing, pattern in HOUSING_PATTERNS:
        if re.search(pattern, text, re.I):
            return housing.value
    return None


def extract_fields(text: str, step: str | None = None) -> dict[str, Any]:
    """Find bill details in one message. `step` is the question just asked, so a bare
    number like "750" can be matched to it. Only valid values are returned."""
    found: dict[str, Any] = {}
    bare = BARE_NUMBER_RE.match(text)
    if bare and step in BARE_NUMBER_STEPS:
        found[step] = bare.group(1)
    else:
        rest = text  # we blank out matched numbers so "12000 kWh" isn't read as a ZIP
        for name, pattern in (("bill_amount", AMOUNT_RE), ("kwh_usage", KWH_RE),
                              ("home_size_sqft", SQFT_RE)):  # fmt: skip
            match = pattern.search(rest)
            if match:
                found[name] = next(g for g in match.groups() if g)
                rest = rest[: match.start()] + " " + rest[match.end() :]
        zip_match = ZIP_RE.search(rest)
        if zip_match:
            found["zip_code"] = zip_match.group(1)
        occupants = _find_occupants(text)
        if occupants:
            found["occupants"] = occupants
        housing = _find_housing(text)
        if housing:
            found["housing_type"] = housing
    cleaned = {name: clean_field(name, value) for name, value in found.items()}
    return {name: value for name, value in cleaned.items() if value is not None}


def _llm_extract(state: ChatState) -> dict[str, Any]:
    """Backup extractor. Any failure just means "nothing found" (rules still work)."""
    if not llm.is_configured():
        return {}
    try:
        turn = llm.chat_turn(EXTRACT_PROMPT, state.history_for_llm(), _collected(state))
    except llm.LLMError:
        return {}
    cleaned = {name: clean_field(name, value) for name, value in turn.extracted_fields.items()}
    return {name: value for name, value in cleaned.items() if value is not None}


def _collected(state: ChatState) -> dict[str, Any]:
    return {name: state.fields[name] for name in FIELD_ORDER if name in state.fields}


# ---------- state updates ----------


def _assumed(state: ChatState) -> list[str]:
    return state.data.setdefault("assumed", [])


def merge_fields(state: ChatState, found: dict[str, Any]) -> territory.TerritoryCheck | None:
    """Save found values. Returns the failed territory check if the ZIP was rejected."""
    rejected = None
    for name, value in found.items():
        if name == "zip_code":
            check = territory.check_zip(value)
            if not check.in_territory:
                rejected = check
                state.fields.pop("zip_code", None)
                continue
        state.fields[name] = value
        if name in _assumed(state):
            _assumed(state).remove(name)
    if "housing_type" in found:
        _refresh_assumed_defaults(state)
    return rejected


def apply_defaults(state: ChatState, names: set[str]) -> None:
    """Fill typical size/occupants for the housing type (benchmarks.json housing_defaults)."""
    housing = HousingType(state.fields.get("housing_type", HousingType.SINGLE_FAMILY.value))
    defaults = bill_comparison.housing_defaults(housing)
    for name in names & DEFAULTABLE:
        state.fields[name] = defaults[name]
        if name not in _assumed(state):
            _assumed(state).append(name)


def _refresh_assumed_defaults(state: ChatState) -> None:
    """If the housing type changes, assumed values must follow the new type."""
    assumed = set(_assumed(state))
    if assumed:
        apply_defaults(state, assumed)


def next_missing(state: ChatState) -> str | None:
    return next((name for name in FIELD_ORDER if name not in state.fields), None)


def _clear_for_new_bill(state: ChatState) -> None:
    """Forget the old bill but keep the page's upload bookkeeping (which PDFs were read)."""
    kept = {k: v for k, v in state.data.items() if k in ("processed_files", "upload_token")}
    state.fields.clear()
    state.data.clear()
    state.data.update(kept)
    state.status = "collecting"
    state.step = None


# ---------- assistant messages ----------


def ask(state: ChatState, field: str, intro: str = "") -> None:
    """Ask for one missing detail, with chips where they help."""
    state.step = field
    choices: list[Choice] = []
    if field == "housing_type":
        choices = housing_choices()
    elif field == "occupants":
        choices = [Choice(label=str(n), value=str(n)) for n in range(1, 6)]
        choices.append(Choice(label="Not sure", value="not sure"))
    elif field == "home_size_sqft":
        choices = [Choice(label="Not sure", value="not sure")]
    state.add_assistant(f"{intro} {QUESTIONS[field]}".strip(), choices)


def _out_of_territory(state: ChatState, check: territory.TerritoryCheck) -> None:
    state.step = "zip_code"
    link = territory.official_lookup_url()
    state.add_assistant(
        f"{check.message} [Check your address on smud.org]({link}). "
        "Do you have a ZIP code in SMUD's service area?"
    )


def _value_lines(state: ChatState) -> list[str]:
    fields, assumed = state.fields, _assumed(state)
    rows = [
        ("Bill amount", "bill_amount", lambda v: money(v)),
        ("Energy used", "kwh_usage", lambda v: f"{v:,.0f} kWh"),
        ("ZIP code", "zip_code", str),
        ("Home type", "housing_type", lambda v: HOUSING_LABELS[HousingType(v)]),
        ("Home size", "home_size_sqft", lambda v: f"{v:,} sq ft"),
        ("People at home", "occupants", str),
    ]
    lines = []
    for label, name, fmt in rows:
        if name in fields:
            note = " *(assumed)*" if name in assumed else ""
            lines.append(f"- {label}: **{fmt(fields[name])}**{note}")
        else:
            lines.append(f"- {label}: *not found*")
    return lines


def show_confirmation(state: ChatState, intro: str) -> None:
    """Show the values back so the customer can fix them before results (SMUD-202 AC5)."""
    state.step = "confirm"
    text = intro + "\n\n" + "\n".join(_value_lines(state))
    if _assumed(state):
        text += "\n\nValues marked *assumed* are typical for homes like yours."
    text += "\n\nDoes this look right?"
    choices = [
        Choice(label="Yes, compare", value="yes"),
        Choice(label="Change something", value="change"),
    ]
    state.add_assistant(text, choices)


def show_results(state: ChatState) -> None:
    """Run the comparison and add the results block (SMUD-203)."""
    try:
        inputs = BillComparisonInput(**_collected(state))
        result = bill_comparison.compare_bill(inputs)
    except bill_comparison.OutOfTerritoryError:
        # merge_fields already checks the ZIP, so this is only a safety net.
        check = territory.check_zip(str(state.fields.pop("zip_code", "")))
        _out_of_territory(state, check)
        return
    except ValidationError:
        # Should not happen (values are cleaned on the way in); ask again instead of failing.
        state.fields.clear()
        ask(state, FIELD_ORDER[0], "Sorry, some of those numbers didn't look right.")
        return

    # Older result cards in the transcript are drawn plainly so only one uses the card key.
    for message in state.messages:
        if message.block and message.block.get("type") == "bill_result":
            message.block["superseded"] = True

    data = result.model_dump(mode="json")
    data["assumed"] = list(_assumed(state))
    state.data["result"] = data
    state.data.pop("from_pdf", None)
    state.status = "reported"
    state.step = None
    state.add_assistant(
        "Here's how your bill compares. Want to ask about these numbers, or compare another bill?",
        [Choice(label="Compare another bill", value=START_AGAIN)],
        block={"type": "bill_result", "data": data},
    )


def _continue(state: ChatState, intro: str = "") -> None:
    """Ask the next missing detail, or move on to confirmation / results."""
    missing = next_missing(state)
    if missing:
        ask(state, missing, intro)
    elif state.data.get("from_pdf"):
        show_confirmation(state, "Thanks! Here's what I have now:")
    else:
        show_results(state)


# ---------- public API used by the page ----------


def start() -> ChatState:
    state = ChatState()
    state.add_assistant(
        "Hi! I can compare your SMUD bill with similar homes nearby. Tell me your bill amount, "
        "kWh used, ZIP code, type of home, its size and how many people live there, or upload "
        "a PDF bill above. What does your latest bill say?",
        [Choice(label=DEMO_STARTER, value=DEMO_STARTER)],
    )
    return state


def respond(state: ChatState, text: str) -> None:
    """Handle one user message. The chat panel has already added it to the transcript."""
    if START_AGAIN_RE.search(text):
        _clear_for_new_bill(state)
        state.add_assistant(
            "Sure! Tell me about the new bill: the amount, kWh used and your ZIP code. "
            "What was the total?"
        )
        state.step = "bill_amount"
        return
    if state.status == "reported":
        _respond_after_report(state, text)
    elif state.step == "confirm":
        _respond_to_confirm(state, text)
    else:
        _respond_collecting(state, text)


def _respond_collecting(state: ChatState, text: str) -> None:
    step = state.step
    found = extract_fields(text, step)
    if not found and step in DEFAULTABLE and NOT_SURE_RE.search(text):
        apply_defaults(state, {step})
        _continue(state, "No problem, I'll use a typical value.")
        return
    if not found:
        found = _llm_extract(state)
    if not found:
        question = step or next_missing(state) or FIELD_ORDER[0]
        ask(state, question, "Sorry, I didn't catch that.")
        return
    rejected = merge_fields(state, found)
    if rejected:
        _out_of_territory(state, rejected)
        return
    _continue(state, "Thanks!")


def _respond_to_confirm(state: ChatState, text: str) -> None:
    if YES_RE.search(text):
        missing = next_missing(state)
        if missing:
            ask(state, missing)
        else:
            show_results(state)
        return
    found = extract_fields(text) or _llm_extract(state)
    if found:
        rejected = merge_fields(state, found)
        if rejected:
            _out_of_territory(state, rejected)
            return
        _continue(state)
        return
    state.add_assistant(
        'No problem. Tell me what to change, for example "it was 820 kWh" or '
        '"it\'s a condo". What should I fix?'
    )


def _respond_after_report(state: ChatState, text: str) -> None:
    """After results: new numbers re-run the comparison; anything else is a follow-up."""
    found = extract_fields(text)
    if found:
        rejected = merge_fields(state, found)
        if rejected:
            state.status = "collecting"
            _out_of_territory(state, rejected)
            return
        show_results(state)
        return
    state.add_assistant(
        answer_follow_up(state, text), [Choice(label="Compare another bill", value=START_AGAIN)]
    )


def answer_follow_up(state: ChatState, question: str) -> str:
    """Explain the shown report. Uses the LLM if available, otherwise a plain recap."""
    report = state.data.get("result", {})
    recap = " ".join(report.get("summary_lines", []))
    if llm.is_configured():
        prompt = f"Report data (JSON): {json.dumps(report)}\n\nCustomer question: {question}"
        try:
            return markdown_safe(llm.complete_text(FOLLOW_UP_PROMPT, prompt))
        except llm.LLMError:
            pass  # fall through to the plain recap below
    return (
        "I can only explain the numbers in your comparison. In short: "
        f"{markdown_safe(recap)} Is there anything else about this bill you'd like to check?"
    )


def handle_pdf(state: ChatState, file_bytes: bytes) -> None:
    """Read an uploaded bill and show the values for the customer to confirm (SMUD-202)."""
    try:
        found = bill_pdf.parse_bill_pdf(file_bytes)
    except bill_pdf.BillPdfError as error:
        state.add_assistant(str(error))
        return

    if state.status == "reported":  # a new bill after results starts a new comparison
        _clear_for_new_bill(state)
    state.status = "collecting"
    state.data["from_pdf"] = True
    cleaned = {name: clean_field(name, found[name]) for name in FIELD_ORDER if name in found}
    rejected = merge_fields(state, {k: v for k, v in cleaned.items() if v is not None})
    if "housing_type" in state.fields:
        apply_defaults(state, DEFAULTABLE - state.fields.keys())
    if rejected:
        _out_of_territory(state, rejected)
        return
    missing = next_missing(state)
    if missing:
        intro = "I read your bill. Here's what I found:\n\n" + "\n".join(_value_lines(state))
        ask(state, missing, intro + "\n\n")
    else:
        show_confirmation(state, "I read your bill. Here's what I found:")
