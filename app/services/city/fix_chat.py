"""RanchoFix chat: report a street problem (CITY-101 to 106, doc 04 section 4).

Plain Python: no Streamlit here. The page hands start() and respond() to chat_panel, and
calls handle_photo() when a new photo arrives in the photo input above the chat.

On every message respond():
1. runs the safety gate FIRST (CITY-103): danger -> emergency panel, status "emergency",
   nothing saved, chat locked until Start over;
2. otherwise answers the current step (state.step) and asks the next open question.

Typed reports are rule-based (keywords from fix_categories.json), so they work without
OpenAI. Only photos need the OpenAI key.
"""

import hashlib
import re
from uuid import uuid4

from pydantic import ValidationError

from app.models.chat import ChatState, Choice, chips
from app.models.city_fix import FixCategory, FixEmergency, FixQuestion, FixRequest
from app.services import llm, moderation
from app.services.city import city_area, fix_cases, fix_categories, fix_photo, fix_safety
from app.utils.log import get_logger

logger = get_logger(__name__)

MODULE_KEY = "city_fix"
MAX_TEXT = 500  # characters kept from a typed description
MAX_SHORT_TEXT = 100  # characters kept from a short answer (details, name)
TOPIC = "street problems"  # for the content check's polite redirect

GREETING = (
    "Hi! I can help you prepare a demo request about a street problem in Rancho Cordova. "
    "Add a photo above, or tell me what you see. What would you like to report?"
)
# Short chip names for the greeting (doc 04 CITY-101 AC2). Categories added later by
# students fall back to their label from the data file.
CHIP_NAMES = {
    "pothole": "Pothole",
    "sidewalk": "Sidewalk",
    "graffiti": "Graffiti",
    "illegal_dumping": "Illegal dumping",
    "other": "Something else",
}
# How the photo answer names a category: "This looks like a **pothole**. Is that right?"
PHOTO_NAMES = {
    "pothole": "a **pothole**",
    "sidewalk": "a **damaged sidewalk or curb**",
    "graffiti": "**graffiti**",
    "illegal_dumping": "**illegal dumping**",
}
CONFIRM_CATEGORY_CHOICES = [
    Choice(label="Yes", value="yes"),
    Choice(label="Choose another", value="choose"),
]
EMERGENCY_TEXT = (
    "This sounds like it could be dangerous, so I won't take a request here. "
    "If anyone is hurt or in danger, call **911** now."
)
CHOOSE_TEXT = "Which of these is closest to the problem?"
DESCRIPTION_QUESTION = "Can you describe the problem in a sentence or two?"
YES_WORDS = {"yes", "y", "yeah", "yep", "correct", "right", "that's right", "thats right"}
NO_WORDS = {"no", "n", "nope", "choose", "choose another", "not right", "that's not right"}
MIN_DESCRIPTION_WORDS = 3  # shorter first messages ("hi", "pothole") are not a description

LOCATION_QUESTION = (
    "Where is it? An address or the nearest cross streets, plus the ZIP. "
    "For example: Folsom Blvd and Sunrise Blvd, 95670?"
)
ZIP_QUESTION = "Thanks. What's the 5-digit ZIP code there?"
STREET_QUESTION = "Thanks. What's the address or the nearest cross streets?"
OUTSIDE_RETRY = (
    "If the problem is somewhere else in Rancho Cordova, what's that address or the "
    "nearest cross streets, plus the ZIP?"
)
NAME_QUESTION = (
    "If you like, what name should go on the request, so the City could follow up? "
    "This is optional."
)
CONTACT_QUESTION = "And a phone number or email, so the City could follow up? This is optional."
CONTACT_RETRY = "I didn't catch a phone number or email. Could you check it, or tap **Skip**?"
SKIP = "Skip"
# Details: only "skip" skips, because "No" can be a real answer ("Is it in a traffic lane?").
DETAIL_SKIP_WORDS = {"skip", "skip it", "skip this"}
CONTACT_SKIP_WORDS = DETAIL_SKIP_WORDS | {"no", "no thanks", "none", "nope", "n/a"}
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", re.IGNORECASE)
MIN_STREET_LETTERS = 3  # "95670" alone has no street; "Main St 95670" does

REVIEW_TEXT = "Here's your request. Nothing is saved until you tap **Submit request**."
REVIEW_CHOICES = [
    Choice(label="Submit request", value="submit"),
    Choice(label="Edit description", value="edit"),
    Choice(label="Start over", value="start over"),
]
REVIEW_HINT = "When it looks right, tap **Submit request**. You can also edit the description."
EDIT_QUESTION = "Sure. What should the description say? I'll replace the old one."
KEEP_CHOICE = Choice(label="Keep the current one", value="keep")
SAVED_TEXT = "Your request is saved. Here's your demo receipt."
ALREADY_SAVED = "Your request is saved. Press **Start over** to report something else."
INCOMPLETE_TEXT = "Some details look incomplete. Please press **Start over** and try again."
SUBMIT_WORDS = {"submit", "submit request", "send", "yes", "looks good", "looks right"}
EDIT_WORDS = {"edit", "edit description", "change", "change description"}
RESTART_WORDS = {"start over", "restart"}


# ---------- start and photo key ----------


def category_choices(categories: list[FixCategory] | None = None) -> list[Choice]:
    """One chip per category, in data file order. The chip sends the category id."""
    categories = categories or fix_categories.load_categories()
    return [Choice(label=CHIP_NAMES.get(c.id, c.label), value=c.id) for c in categories]


def start() -> ChatState:
    """The greeting with category chips. Each new chat gets a new photo widget key."""
    state = ChatState()
    # A new key after "Start over" gives an empty photo widget, so the old photo is gone.
    state.data["photo_token"] = uuid4().hex[:8]
    state.add_assistant(GREETING, category_choices())
    return state


def photo_key(state: ChatState) -> str:
    """The widget key for photo_input; it changes with every new chat (Start over)."""
    return f"{MODULE_KEY}_photo_{state.data.get('photo_token', 'first')}"


# ---------- small helpers ----------


def _normalize(text: str) -> str:
    return " ".join((text or "").lower().replace("’", "'").split()).strip(" .!")


def _clip(text: str) -> str:
    return " ".join((text or "").split())[:MAX_TEXT].rstrip()


def _is_description(text: str) -> bool:
    return len(text.split()) >= MIN_DESCRIPTION_WORDS


def _chosen_category(text: str) -> FixCategory | None:
    """A category picked with a chip (its id) or typed as its chip name or label."""
    norm = _normalize(text)
    for category in fix_categories.load_categories():
        names = {category.id, category.label.lower(), CHIP_NAMES.get(category.id, "").lower()}
        if norm in names or norm.replace(" ", "_") == category.id:
            return category
    return None


def _category(state: ChatState) -> FixCategory | None:
    return fix_categories.get_category(state.fields.get("category"))


# ---------- safety ----------


def show_emergency(state: ChatState, info: FixEmergency) -> None:
    """Lock the chat on the emergency panel. Only Start over leaves it; nothing is saved."""
    state.status = "emergency"
    state.step = None
    state.data["progress"] = None
    logger.info("RanchoFix emergency shown: keyword=%s", info.keyword)  # never user text
    state.add_assistant(
        EMERGENCY_TEXT, block={"type": "emergency", "data": info.model_dump(mode="json")}
    )


# ---------- the step engine ----------


def _detail_steps(state: ChatState) -> list[str]:
    category = _category(state)
    return [f"detail:{q.id}" for q in category.questions] if category else []


def next_step(state: ChatState) -> str:
    """The first question that has no answer yet.

    Answered or skipped fields are never asked again (CITY-104 AC4).
    """
    fields = state.fields
    if not fields.get("category"):
        return "category"
    if not fields.get("description"):
        return "description"
    if not fields.get("location") and not fields.get("zip_code"):
        return "location"
    if not fields.get("zip_code"):
        return "zip"
    if not fields.get("location"):
        return "street"
    details = fields.get("details", {})
    for step in _detail_steps(state):
        if step.removeprefix("detail:") not in details:
            return step
    if "name" not in fields:
        return "name"
    if "contact" not in fields:
        return "contact"
    return "review"


def _progress(state: ChatState, step: str) -> str | None:
    """ "Step 4 of ~8" for the caption above the chat (doc 02 section 7)."""
    steps = ["category", "description", "location", *_detail_steps(state), "name", "contact"]
    steps.append("review")
    shown = "location" if step in ("zip", "street") else step
    if shown not in steps:
        return None
    return f"Step {steps.index(shown) + 1} of ~{len(steps)}"


def _question(state: ChatState, step: str) -> tuple[str, list[Choice]]:
    """The question text and chips for one step."""
    simple = {
        "description": DESCRIPTION_QUESTION,
        "location": LOCATION_QUESTION,
        "zip": ZIP_QUESTION,
        "street": STREET_QUESTION,
    }
    if step in simple:
        return simple[step], []
    if step == "category":
        return CHOOSE_TEXT, category_choices()
    if step.startswith("detail:"):
        question = _detail_question(state, step.removeprefix("detail:"))
        if question:
            return f"{question.text} This is optional.", chips(*question.chips, SKIP)
    if step == "name":
        return NAME_QUESTION, chips(SKIP)
    if step == "contact":
        return CONTACT_QUESTION, chips(SKIP)
    return REVIEW_HINT, list(REVIEW_CHOICES)  # not reached: review has its own card


def _ask_next(state: ChatState, prefix: str = "") -> None:
    """Ask the next open question (one question per turn, doc 02 section 7)."""
    step = next_step(state)
    state.step = step
    state.data["progress"] = _progress(state, step)
    if step == "review":
        _show_review(state, prefix)
        return
    text, options = _question(state, step)
    state.add_assistant(prefix + text, options)


def _set_category(state: ChatState, category: FixCategory) -> None:
    """Remember the category; a description typed before choosing it is kept."""
    state.fields["category"] = category.id
    pending = state.data.pop("pending_description", "")
    if pending and not state.fields.get("description"):
        state.fields["description"] = pending
    _ask_next(state, f"Thanks. I'll file this as **{category.label}**.\n\n")


def respond(state: ChatState, text: str) -> None:
    """Handle one user message. The panel already added it to the transcript."""
    if state.status == "emergency":
        return  # only Start over leaves emergency mode (the panel hides the input anyway)
    emergency = fix_safety.check_emergency(text)  # safety first, on every message
    if emergency:
        show_emergency(state, emergency)
        return
    if state.status == "reported":
        state.add_assistant(ALREADY_SAVED)
        return
    step = state.step or "category"
    if not _passes_content_check(state, text, step):
        _ask_next(state, moderation.flagged_message(TOPIC) + "\n\n")  # nothing is kept
        return
    if step == "confirm_category":
        _handle_confirm_category(state, text)
    elif step == "category":
        _handle_category(state, text)
    elif step == "description":
        state.fields["description"] = _clip(text)
        _ask_next(state, "Got it. ")
    elif step in ("location", "zip", "street"):
        _handle_location(state, text, step)
    elif step.startswith("detail:"):
        _handle_detail(state, text, step.removeprefix("detail:"))
    elif step == "name":
        _handle_name(state, text)
    elif step == "contact":
        _handle_contact(state, text)
    elif step == "review":
        _handle_review(state, text)
    elif step == "edit_description":
        _handle_edit(state, text)
    else:
        _ask_next(state)


def _is_chip_answer(state: ChatState, text: str) -> bool:
    """True when the text is one of the chips we offered (our own words, nothing to check).

    The panel already added the user's message, so the last assistant message is the
    question that offered the chips.
    """
    last = state.last_assistant()
    return last is not None and any(text in (c.value, c.label) for c in last.choices)


def _passes_content_check(state: ChatState, text: str, step: str) -> bool:
    """The content check on typed text, when OpenAI is set up (NFR-MOD-01, CITY-104).

    Skipped for chip answers, and for the phone/email step: that answer must match a
    phone or email pattern anyway, and contact details go nowhere else (NFR-PRIV-03).
    If the check itself fails, text continues on these rule-based steps.
    """
    if not llm.is_configured() or step == "contact" or _is_chip_answer(state, text):
        return True
    return moderation.check_content(text=text).allowed


def _handle_category(state: ChatState, text: str) -> None:
    """A chip, a typed category name, or a typed report with category keywords."""
    chosen = _chosen_category(text)
    if chosen:
        _set_category(state, chosen)
        return
    if _is_description(text) and not state.fields.get("description"):
        state.data["pending_description"] = _clip(text)
    found = fix_categories.detect_categories(text)
    if len(found) == 1:
        _set_category(state, found[0])
    elif found:  # words from two categories: let the user pick between them
        state.step = "category"
        state.add_assistant("Which one fits best?", category_choices(found))
    else:
        state.step = "category"
        state.add_assistant(CHOOSE_TEXT, category_choices())


def _handle_confirm_category(state: ChatState, text: str) -> None:
    """After a confident photo: Yes keeps the suggestion, Choose another shows the list."""
    norm = _normalize(text)
    suggested = fix_categories.get_category(state.data.pop("suggested_category", None))
    if norm in YES_WORDS and suggested:
        _set_category(state, suggested)
    elif norm in NO_WORDS:
        state.step = "category"
        state.add_assistant("No problem. " + CHOOSE_TEXT, category_choices())
    else:  # the user may simply type the right category
        _handle_category(state, text)


# ---------- location and details (CITY-104) ----------


def _has_street(text: str) -> bool:
    """True when the answer has more than a ZIP: some letters for a street or place."""
    without_zip = re.sub(r"\d{5}(-\d{4})?", " ", text)
    return len(re.findall(r"[A-Za-z]", without_zip)) >= MIN_STREET_LETTERS


def _handle_location(state: ChatState, text: str, step: str) -> None:
    """One answer can fill both the place and the ZIP; then the City area check runs."""
    fields = state.fields
    area = city_area.check_city_area(text)
    if step != "zip" and _has_street(text):
        fields["location"] = _clip(text)
    if area.status == "no_zip":
        if step == "zip" or not fields.get("location"):
            state.add_assistant(f"{area.message} {_question(state, step)[0]}")
            return
        _ask_next(state)  # we have the place; ask for the ZIP
        return
    if area.status == "outside":
        # No request outside the City (CITY-104 AC2): forget this place and ZIP.
        fields.pop("location", None)
        fields.pop("zip_code", None)
        state.step = "location"
        state.add_assistant(
            f"{area.message} You can check an exact address on the "
            f"[County Parcel Viewer]({city_area.check_address_url()}). {OUTSIDE_RETRY}"
        )
        return
    fields["zip_code"] = area.zip_code
    fields["area_status"] = area.status
    fields["area_note"] = area.message if area.status == "maybe" else ""
    if area.status == "maybe":  # note it and continue; the request can still be saved
        note = f"{area.message} [County Parcel Viewer]({city_area.check_address_url()})\n\n"
    else:
        note = f"{area.message} "
    _ask_next(state, note)


def _detail_question(state: ChatState, question_id: str) -> FixQuestion | None:
    category = _category(state)
    questions = category.questions if category else []
    return next((q for q in questions if q.id == question_id), None)


def _handle_detail(state: ChatState, text: str, question_id: str) -> None:
    """A chip, a typed answer or Skip. Either way the question is never asked again."""
    answer = "" if _normalize(text) in DETAIL_SKIP_WORDS else _clip(text)[:MAX_SHORT_TEXT]
    state.fields.setdefault("details", {})[question_id] = answer
    _ask_next(state, "Thanks. " if answer else "Okay. ")


def _handle_name(state: ChatState, text: str) -> None:
    skipped = _normalize(text) in CONTACT_SKIP_WORDS
    state.fields["name"] = "" if skipped else _clip(text)[:MAX_SHORT_TEXT]
    _ask_next(state, "Okay. " if skipped else "Thanks. ")


def clean_contact(text: str) -> str | None:
    """A US phone number (10 digits) or an email address, tidied; None if it is neither."""
    value = text.strip()
    if EMAIL_PATTERN.match(value):
        return value
    digits = re.sub(r"\D", "", value)
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    if len(digits) == 10 and not re.search(r"[A-Za-z]", value):
        return f"{digits[:3]}-{digits[3:6]}-{digits[6:]}"
    return None


def _handle_contact(state: ChatState, text: str) -> None:
    if _normalize(text) in CONTACT_SKIP_WORDS:
        state.fields["contact"] = ""
        _ask_next(state, "Okay. ")
        return
    contact = clean_contact(text)
    if contact is None:
        state.add_assistant(CONTACT_RETRY, chips(SKIP))
        return
    state.fields["contact"] = contact
    _ask_next(state, "Thanks. ")


# ---------- review and edit (CITY-105) ----------


def contact_text(fields: dict) -> str:
    parts = [part for part in (fields.get("name"), fields.get("contact")) if part]
    return ", ".join(parts) if parts else "No contact"


def review_rows(state: ChatState) -> list[tuple[str, str]]:
    """(label, value) rows for the review card, in plain words (doc 02 section 7)."""
    fields = state.fields
    category = _category(state)
    rows: list[tuple[str, str]] = []
    if category:
        department = fix_cases.department_text(category)
        rows += [("Problem", category.label), ("Department", department)]
    where = fix_cases.location_text(fields.get("location", ""), fields.get("zip_code"))
    rows += [("Description", fields.get("description", "")), ("Where", where)]
    if fields.get("area_note"):
        rows.append(("City area", fields["area_note"]))
    for question in category.questions if category else []:
        answer = fields.get("details", {}).get(question.id)
        if answer:
            rows.append((question.text, answer))
    rows.append(("Contact", contact_text(fields)))
    return rows


def _show_review(state: ChatState, prefix: str = "") -> None:
    """The review card. Nothing is saved before Submit request (CITY-105 AC3)."""
    # Only the newest card may use the styled key (Streamlit keys must be unique).
    for message in state.messages:
        if message.block and message.block.get("type") == "fix_review":
            message.block = {**message.block, "type": "fix_review_old"}
    state.step = "review"
    state.add_assistant(
        prefix + REVIEW_TEXT,
        list(REVIEW_CHOICES),
        block={
            "type": "fix_review",
            "rows": [list(row) for row in review_rows(state)],
            "has_photo": photo_for_review(state) is not None,
        },
    )


def _restart(state: ChatState) -> None:
    """The Start over chip: the same reset as the Start over button, done in place."""
    fresh = start()  # new photo token, so the photo widget comes back empty
    state.messages = fresh.messages
    state.status = fresh.status
    state.fields = {}
    state.step = None
    state.data = fresh.data


def _handle_review(state: ChatState, text: str) -> None:
    norm = _normalize(text)
    if norm in SUBMIT_WORDS:
        _submit(state)
    elif norm in EDIT_WORDS:
        state.step = "edit_description"
        state.add_assistant(EDIT_QUESTION, [KEEP_CHOICE])
    elif norm in RESTART_WORDS:
        _restart(state)
    else:
        state.add_assistant(REVIEW_HINT, list(REVIEW_CHOICES))


def _handle_edit(state: ChatState, text: str) -> None:
    """Replace the description with the user's text (the safety gate already ran on it)."""
    if _normalize(text) == KEEP_CHOICE.value:
        _show_review(state, "Okay, I kept it. ")
        return
    state.fields["description"] = _clip(text)
    _show_review(state, "Updated. ")


# ---------- submit (CITY-106) ----------


def build_request(state: ChatState) -> FixRequest:
    """The reviewed answers as a FixRequest. Raises ValidationError if something is missing."""
    fields = state.fields
    return FixRequest(
        category=fields.get("category", ""),
        description=fields.get("description", ""),
        location=fields.get("location", ""),
        zip_code=fields.get("zip_code") or "",
        details={key: value for key, value in fields.get("details", {}).items() if value},
        contact_name=fields.get("name", ""),
        contact=fields.get("contact", ""),
        photo_attached=photo_for_review(state) is not None,
    )


def _submit(state: ChatState) -> None:
    """Re-check safety and City area, save the demo file, then show the receipt."""
    try:
        receipt = fix_cases.submit_request(build_request(state))
    except fix_cases.EmergencyFound as found:
        show_emergency(state, found.info)
        return
    except fix_cases.OutsideCity as outside:
        state.fields.pop("location", None)
        state.fields.pop("zip_code", None)
        state.step = "location"
        state.add_assistant(
            f"{outside} You can check an exact address on the "
            f"[County Parcel Viewer]({city_area.check_address_url()}). {OUTSIDE_RETRY}"
        )
        return
    except (ValidationError, ValueError) as error:
        # Log the error type only: the message could hold the user's answers (NFR-PRIV-04).
        logger.warning("RanchoFix request not saved: %s", type(error).__name__)
        state.add_assistant(INCOMPLETE_TEXT)
        return
    state.status = "reported"
    state.step = None
    state.data["progress"] = None
    logger.info("RanchoFix request saved: %s", receipt.case_id)  # case ID only
    state.add_assistant(
        SAVED_TEXT, block={"type": "fix_receipt", "data": receipt.model_dump(mode="json")}
    )


# ---------- photos (CITY-102) ----------


def _digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def is_new_photo(state: ChatState, raw: bytes) -> bool:
    """True the first time this chat sees these photo bytes (Streamlit reruns a lot)."""
    return _digest(raw) not in state.data.get("photo_digests", [])


def photo_for_review(state: ChatState) -> bytes | None:
    """The prepared photo (in memory only) for the review thumbnail."""
    return state.data.get("photo_jpeg")


def handle_photo(state: ChatState, raw: bytes) -> None:
    """A new photo: read it, run the safety gate on what the AI saw, then ask to confirm."""
    if not is_new_photo(state, raw):
        return
    state.data.setdefault("photo_digests", []).append(_digest(raw))
    if state.status == "emergency":
        return
    if state.status == "reported":
        state.add_assistant(ALREADY_SAVED)
        return
    reading = fix_photo.read_photo(raw)
    if reading.outcome == "emergency" and reading.emergency:
        show_emergency(state, reading.emergency)
        return
    if reading.outcome == "refused":
        _ask_next(state, reading.message + "\n\n")
        return
    state.data["photo_jpeg"] = reading.jpeg
    if reading.description and not state.fields.get("description"):
        state.fields["description"] = reading.description
    if state.fields.get("category"):  # the category is already chosen: just attach it
        _ask_next(state, "Thanks, I added your photo.\n\n")
    elif reading.outcome == "confident" and reading.category_id:
        _suggest_category(state, reading.category_id, reading.description)
    else:
        state.step = "category"
        state.add_assistant(f"{reading.message} {CHOOSE_TEXT}", category_choices())


def _suggest_category(state: ChatState, category_id: str, description: str) -> None:
    category = fix_categories.get_category(category_id)
    label = category.label.lower() if category else category_id
    name = PHOTO_NAMES.get(category_id, f"**{label}**")
    seen = f"{description}\n\n" if description else ""
    state.data["suggested_category"] = category_id
    state.step = "confirm_category"
    state.add_assistant(
        f"{seen}This looks like {name}. Is that right?", list(CONFIRM_CATEGORY_CHOICES)
    )
