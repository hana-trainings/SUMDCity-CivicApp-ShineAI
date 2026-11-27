"""Report type detection, greeting, graffiti and unknown handling (SMUD-301, SMUD-306)."""

import pytest

from app.models.chat import ChatState
from app.services.seed_data import load_json
from app.services.smud import issue_chat
from app.services.smud.issue_report_types import (
    detect_report_type,
    is_confirm,
    is_skip,
    parse_email,
    parse_phone,
)


def talk(state: ChatState, *messages: str) -> ChatState:
    for text in messages:
        state.add_user(text)
        issue_chat.respond(state, text)
    return state


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Streetlight out", "streetlight"),
        ("the street lamp on my block is dark", "streetlight"),
        ("Power theft", "power_theft"),
        ("someone is stealing power from the meter", "power_theft"),
        ("there's graffiti on the pole", "pole_graffiti"),
        ("Something else", "unknown"),
        ("4512 Hedgerow Dr, Folsom, CA 95630", "unknown"),
    ],
)
def test_detect_report_type(text, expected):
    assert detect_report_type(text) == expected


def test_greeting_offers_four_chips():
    state = issue_chat.start()
    labels = [choice.label for choice in state.messages[0].choices]
    assert labels == ["Streetlight out", "Power theft", "Power line down", "Something else"]
    assert state.status == "collecting"


def test_pole_graffiti_is_coming_soon_without_case(cases_dir):
    state = talk(issue_chat.start(), "I want to report graffiti on a pole")
    block = state.messages[-1].block
    url = load_json("smud/issue_keywords.json")["report_types"]["pole_graffiti"]["official_url"]
    assert block["type"] == "coming_soon"
    assert block["url"] == url
    assert "coming soon" in state.messages[-1].content.lower()
    assert state.status == "collecting"
    assert not state.data.get("flow")
    assert not cases_dir.exists()


def test_unknown_asks_streetlight_theft_or_emergency():
    state = talk(issue_chat.start(), "Something else")
    reply = state.messages[-1]
    assert [c.label for c in reply.choices] == ["Streetlight out", "Power theft", "Power line down"]
    assert "emergency" in reply.content.lower()
    assert not state.data.get("flow")


def test_address_only_first_message_does_not_submit(cases_dir):
    state = talk(issue_chat.start(), "4512 Hedgerow Dr, Folsom, CA 95630")
    assert state.status == "collecting"
    assert state.step is None
    assert not cases_dir.exists()


def test_language_helpers():
    assert is_skip("I don't know the pole number")
    assert is_skip("Skip")
    assert not is_skip("123456")
    assert is_confirm("submit")
    assert is_confirm("Yes, looks good")
    assert not is_confirm("no")
    assert parse_phone("call (916) 555-1234 please") == "9165551234"
    assert parse_phone("12345") is None
    assert parse_email("me at a@b.com") == "a@b.com"


def test_no_internal_field_names_in_questions():
    from app.services.smud import power_theft_flow, streetlight_flow

    for flow in (streetlight_flow, power_theft_flow):
        fields = {"property_type": "private", "preferred_contact_method": "phone"}
        for step in flow.STEPS:
            text, _, _ = flow.question(fields, step)
            assert "_" not in text, (step, text)
