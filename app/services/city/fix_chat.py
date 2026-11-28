"""RanchoFix chat: report a street problem (CITY-101 to 106, doc 04 section 4).

Plain Python: no Streamlit here. The page hands start() and respond() to chat_panel.
"""

from uuid import uuid4

from app.models.chat import ChatState, Choice
from app.models.city_fix import FixCategory
from app.services.city import fix_categories

MODULE_KEY = "city_fix"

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


def category_choices() -> list[Choice]:
    """One chip per category, in data file order. The chip sends the category id."""
    return [
        Choice(label=CHIP_NAMES.get(category.id, category.label), value=category.id)
        for category in fix_categories.load_categories()
    ]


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


def _normalize(text: str) -> str:
    return " ".join((text or "").lower().split())


def _chosen_category(text: str) -> FixCategory | None:
    """A category picked with a chip (its id) or typed as its chip name or label."""
    norm = _normalize(text)
    for category in fix_categories.load_categories():
        names = {category.id, category.label.lower(), CHIP_NAMES.get(category.id, "").lower()}
        if norm in names or norm.replace(" ", "_") == category.id:
            return category
    return None


def respond(state: ChatState, text: str) -> None:
    """Handle one user message. The panel already added it to the transcript."""
    category = _chosen_category(text)
    if category is None:
        state.add_assistant("Which of these is closest to the problem?", category_choices())
        return
    state.fields["category"] = category.id
    state.add_assistant(f"Got it: **{category.label}**.")
