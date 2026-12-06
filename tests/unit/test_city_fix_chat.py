"""RanchoFix chat tests (CITY-101 onward). Plain Python, offline, no Streamlit."""

from app.models.chat import ChatState
from app.services.city import fix_chat


def talk(state: ChatState, *messages: str) -> ChatState:
    """Send messages the way chat_panel does: add the user message, then respond."""
    for text in messages:
        state.add_user(text)
        fix_chat.respond(state, text)
    return state


def test_greeting_offers_the_five_category_chips():
    state = fix_chat.start()
    greeting = state.messages[0]
    assert greeting.role == "assistant"
    assert greeting.content.endswith("?")
    assert [c.label for c in greeting.choices] == [
        "Pothole",
        "Sidewalk",
        "Graffiti",
        "Illegal dumping",
        "Something else",
    ]
    assert [c.value for c in greeting.choices][0] == "pothole"


def test_each_chat_gets_its_own_photo_widget_key():
    assert fix_chat.photo_key(fix_chat.start()) != fix_chat.photo_key(fix_chat.start())
    assert fix_chat.photo_key(fix_chat.start()).startswith("city_fix_photo_")


def test_chip_picks_the_category():
    state = talk(fix_chat.start(), "graffiti")
    assert state.fields["category"] == "graffiti"
