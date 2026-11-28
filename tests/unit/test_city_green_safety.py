"""RanchoGreen safety note (CITY-204). Rule-based: no OpenAI key in these tests."""

import pytest

from app.services.city import green_chat, waste

SAFETY_ITEMS = [item for item in waste.items() if item.safety]
DONT_TOUCH_ITEMS = {"needle", "fireworks"}  # sharps, ammunition and fireworks


def chat(*messages: str):
    state = green_chat.start()
    for text in messages:
        state.add_user(text)
        green_chat.respond(state, text)
    return state


def replies_after_user(state):
    """Assistant messages after the last user message, in order."""
    last_user = max(i for i, m in enumerate(state.messages) if m.role == "user")
    return [m for m in state.messages[last_user + 1 :] if m.role == "assistant"]


def test_the_data_flags_the_dangerous_items():
    names = {item.name for item in SAFETY_ITEMS}
    for name in ["needle", "propane tank", "battery", "cleaning products", "fireworks"]:
        assert name in names


@pytest.mark.parametrize("item", SAFETY_ITEMS, ids=lambda item: item.name)
def test_each_safety_item_shows_the_note_before_the_answer(item):
    state = chat(item.name)
    safety, answer = replies_after_user(state)[:2]
    assert "Safety first" in safety.content
    assert waste.NOT_IN_CART in safety.content
    assert waste.CALL_911_IF in safety.content
    assert waste.bin_label(item.bin) in answer.content
    if item.name in DONT_TOUCH_ITEMS:
        assert waste.DONT_TOUCH in safety.content
    else:
        assert waste.DONT_TOUCH not in safety.content


@pytest.mark.parametrize("text", ["sharps", "a syringe", "ammunition", "old bullets"])
def test_aliases_of_dangerous_items_also_say_dont_touch(text):
    safety = replies_after_user(chat(text))[0]
    assert waste.DONT_TOUCH in safety.content
    assert waste.NOT_IN_CART in safety.content


def test_broken_glass_says_dont_touch_even_without_a_safety_item():
    safety = replies_after_user(chat("broken glass"))[0]
    assert waste.DONT_TOUCH in safety.content
    assert waste.NOT_IN_CART not in safety.content


@pytest.mark.parametrize(
    "text", ["my battery is smoking", "the paint can is leaking", "the phone is on fire"]
)
def test_smoking_leaking_or_on_fire_puts_911_first(text):
    safety = replies_after_user(chat(text))[0]
    lines = safety.content.split("\n- ")
    assert waste.CALL_911_NOW in lines[1]  # the first bullet
    assert waste.CALL_911_IF not in safety.content  # not said twice


def test_lithium_battery_tip_says_tape_both_ends():
    answer = replies_after_user(chat("lithium battery"))[1]
    assert "Tape both ends" in answer.block["tip"]


def test_safe_items_have_no_safety_note():
    replies = replies_after_user(chat("pizza box"))
    assert len(replies) == 1
    assert "Safety first" not in replies[0].content


def test_safety_note_needs_no_ai(fake_llm):
    chat("needle")
    assert fake_llm.calls == []
