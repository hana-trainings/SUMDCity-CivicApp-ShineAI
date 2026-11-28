"""Recycling helper chat (RanchoGreen, doc 04 section 5). Plain Python: no Streamlit here.

Flow for a typed message:
0. Safety note first (CITY-204): rule-based, before anything else, works without a key.
1. Match the items list in waste_guide.json (name + aliases). Found -> answer ONLY from
   the data. No AI call, so this works without an OpenAI key (CITY-201 AC2).
2. No match -> the AI step (CITY-202).
"""

from app.models.chat import ChatState, chips
from app.models.city_green import WasteItem
from app.services.city import waste

START_CHIPS = chips("Pizza box", "Battery", "Old phone", "Plastic bag")
GREETING = (
    "Hi! Tell me what you want to throw away, and I'll tell you which cart or drop-off "
    "site it goes to. What item do you have?"
)
NEXT_QUESTION = "What else can I help you sort?"
UNKNOWN_REPLY = (
    "I don't have that item in my list yet. Can you try another name for it, "
    'like "pizza box" or "battery"?'
)


def start() -> ChatState:
    state = ChatState()
    state.add_assistant(GREETING, choices=START_CHIPS)
    state.step = "item"
    return state


def respond(state: ChatState, text: str) -> None:
    item = waste.find_item(text)
    safety_first(state, text, item)
    if item is not None:
        answer_item(state, item)
        return
    _unknown_item(state, text)


def safety_first(state: ChatState, text: str, item: WasteItem | None) -> bool:
    """Add the safety note as its own message BEFORE the answer. True if one was added."""
    lines = waste.safety_lines(text, item)
    if not lines:
        return False
    bullets = "\n".join(f"- {line}" for line in lines)
    state.add_assistant(f":material/warning: **Safety first**\n\n{bullets}")
    return True


def answer_item(state: ChatState, item: WasteItem) -> None:
    """Answer from the data only: the item's bin and tip."""
    state.step = "item"
    lines = [f"**{item.name.capitalize()}** goes to **{waste.bin_label(item.bin)}**."]
    if item.tip:
        lines.append(item.tip)
    lines.append(NEXT_QUESTION)
    state.add_assistant("\n\n".join(lines))


def _unknown_item(state: ChatState, text: str) -> None:
    """Not in the data: the AI step picks a bin (CITY-202)."""
    state.step = "item"
    state.add_assistant(UNKNOWN_REPLY, choices=START_CHIPS)
