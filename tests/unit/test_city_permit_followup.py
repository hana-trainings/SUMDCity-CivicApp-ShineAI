"""CITY-309: follow-up questions answered from the current project's facts only."""

import json

from app.services.city import permit_chat
from app.services.city.contacts import CONFIRM_LINE


def answered_state():
    state = permit_chat.start()
    permit_chat.respond(state, "water heater")
    return state


def test_answer_from_facts_ends_with_confirm_line(fake_llm, fake_moderation):
    fake_llm.replies.append(
        {"found": True, "answer": "A permit expires one year after it is issued."}
    )
    state = answered_state()
    permit_chat.respond(state, "How long is a permit valid?")
    last = state.messages[-1]
    assert last.content.startswith("A permit expires one year")
    assert last.content.endswith(f"*{CONFIRM_LINE}*")
    # Only this project's facts are sent.
    sent = fake_llm.calls[0][1]["content"]
    facts = json.loads(sent.split("Facts: ", 1)[1].split("\n\nQuestion:")[0])
    assert facts["project"]["id"] == "water_heater"
    assert "patio_cover" not in sent


def test_not_in_facts_shows_contact_card(fake_llm, fake_moderation):
    fake_llm.replies.append({"found": False, "answer": ""})
    state = answered_state()
    permit_chat.respond(state, "Can my neighbor help install it?")
    assert state.messages[-1].block["type"] == "permit_contact"
    assert state.step == "answered"


def test_unsafe_reply_is_replaced_by_contact_card(fake_llm, fake_moderation):
    fake_llm.replies.append({"found": True, "answer": "You don't need a permit for that."})
    state = answered_state()
    permit_chat.respond(state, "Do I really need one?")
    contents = " ".join(m.content for m in state.messages)
    assert "don't need a permit" not in contents
    assert state.messages[-1].block["type"] == "permit_contact"


def test_no_key_shows_contact_card():
    state = answered_state()
    permit_chat.respond(state, "How long is a permit valid?")
    assert state.messages[-1].block["type"] == "permit_contact"


def test_naming_another_project_switches(fake_llm, fake_moderation):
    state = answered_state()
    permit_chat.respond(state, "What about a fence?")
    assert state.data["project_id"] == "fence"
    assert fake_llm.calls == []  # matched from the data, no AI
