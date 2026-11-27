"""Safety gate tests (SMUD-302, NFR-SAFE-01..03): emergencies never write a case file."""

import pytest

from app.models.chat import ChatState
from app.models.smud_issue import EMERGENCY_ISSUES, IssueType
from app.services.seed_data import load_json
from app.services.smud import issue_chat, issue_safety

KEYWORDS = load_json("smud/issue_keywords.json")["emergency"]["keywords"]
TYPES = load_json("smud/issue_keywords.json")["emergency"]["issue_types"]


def talk(state: ChatState, *messages: str) -> ChatState:
    """Send messages the way chat_panel does: add the user message, then respond."""
    for text in messages:
        state.add_user(text)
        issue_chat.respond(state, text)
    return state


def assert_emergency(state: ChatState, cases_dir) -> None:
    assert state.status == "emergency"
    block = state.messages[-1].block
    assert block is not None and block["type"] == "emergency"
    assert block["data"]["heading"] == "Stay safe: move at least 35 feet away"
    assert block["data"]["phones"][0]["number"] == "911"  # 911 always first
    assert not cases_dir.exists() or not list(cases_dir.iterdir())


@pytest.mark.parametrize("keyword", KEYWORDS)
def test_every_keyword_triggers_emergency_without_case(keyword, cases_dir):
    state = talk(issue_chat.start(), f"There is a {keyword.upper()} near my house")
    assert_emergency(state, cases_dir)


@pytest.mark.parametrize("issue_type", TYPES)
def test_every_issue_type_triggers_emergency(issue_type, cases_dir):
    state = talk(issue_chat.start(), issue_type)
    assert_emergency(state, cases_dir)
    assert IssueType(issue_type) in EMERGENCY_ISSUES


def test_emergency_mid_flow_stops_the_report(cases_dir):
    state = talk(issue_chat.start(), "Streetlight out", "Cobra cut-off", "wires are sparking")
    assert_emergency(state, cases_dir)
    assert state.step is None
    assert not state.data.get("progress")


def test_emergency_at_confirm_does_not_submit(cases_dir):
    state = talk(
        issue_chat.start(),
        "power theft",
        "yesterday",
        "skip",
        "4041 Iron Bird Dr, Folsom, CA 95630",
        "home",
        "My neighbor ran a cable from the meter to his garage.",
        "no",
    )
    assert state.step == "confirm"
    talk(state, "wait, there's a live wire on the ground")
    assert_emergency(state, cases_dir)


def test_imminent_danger_in_theft_description_is_emergency(cases_dir):
    state = talk(issue_chat.start(), "power theft", "yesterday", "skip",
                 "4041 Iron Bird Dr, Folsom, CA 95630", "home",
                 "Someone could get electrocuted by the hookup wires")
    assert_emergency(state, cases_dir)


def test_damaged_equipment_uses_downed_line_instructions():
    contacts = load_json("smud/emergency_contacts.json")
    info = issue_safety.build_emergency_info(IssueType.DAMAGED_EQUIPMENT)
    assert info.instructions == contacts["safety_instructions"]["downed_line"]


def test_tree_keyword_uses_tree_instructions():
    contacts = load_json("smud/emergency_contacts.json")
    info = issue_safety.check_emergency("a tree on line in my yard")
    assert info is not None
    assert info.instructions == contacts["safety_instructions"]["tree_on_line"]


def test_panel_lists_all_phones_and_links():
    contacts = load_json("smud/emergency_contacts.json")
    info = issue_safety.check_emergency("power line down")
    numbers = [phone.number for phone in info.phones]
    assert numbers[0] == contacts["emergency_phone"]
    for key in ("smud_emergency_phone", "smud_outage_phone",
                "streetlight_hazardous_phone_business", "streetlight_hazardous_phone_after_hours"):
        assert contacts[key] in numbers
    urls = [link.url for link in info.links]
    assert contacts["smud_emergency_url"] in urls
    assert contacts["smud_streetlight_url"] in urls


@pytest.mark.parametrize("text", ["Streetlight out", "power theft", "Something else", "graffiti"])
def test_normal_messages_are_not_emergencies(text):
    assert issue_safety.check_emergency(text) is None
