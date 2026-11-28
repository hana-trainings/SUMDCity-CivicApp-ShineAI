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
from uuid import uuid4

from app.models.chat import ChatState, Choice
from app.models.city_fix import FixCategory, FixEmergency
from app.services.city import fix_categories, fix_photo, fix_safety
from app.utils.log import get_logger

logger = get_logger(__name__)

MODULE_KEY = "city_fix"
MAX_TEXT = 500  # characters kept from a typed description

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
DONE_TEXT = "Thanks! That's everything I need for now."
YES_WORDS = {"yes", "y", "yeah", "yep", "correct", "right", "that's right", "thats right"}
NO_WORDS = {"no", "n", "nope", "choose", "choose another", "not right", "that's not right"}
MIN_DESCRIPTION_WORDS = 3  # shorter first messages ("hi", "pothole") are not a description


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


def next_step(state: ChatState) -> str:
    """The first question that has no answer yet. Answered fields are never asked again."""
    fields = state.fields
    if not fields.get("category"):
        return "category"
    if not fields.get("description"):
        return "description"
    return "done"


def _ask_next(state: ChatState, prefix: str = "") -> None:
    """Ask the next open question (one question per turn, doc 02 section 7)."""
    step = next_step(state)
    state.step = step
    if step == "category":
        state.add_assistant(prefix + CHOOSE_TEXT, category_choices())
    elif step == "description":
        state.add_assistant(prefix + DESCRIPTION_QUESTION)
    else:
        state.add_assistant(prefix + DONE_TEXT)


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
    step = state.step or "category"
    if step == "confirm_category":
        _handle_confirm_category(state, text)
    elif step == "category":
        _handle_category(state, text)
    elif step == "description":
        state.fields["description"] = _clip(text)
        _ask_next(state, "Got it. ")
    else:
        _ask_next(state)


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
