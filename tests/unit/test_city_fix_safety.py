"""RanchoFix safety gate tests (CITY-103, NFR-CITY-05): emergencies never write a file.

No OpenAI key is set in these tests, which proves the gate is rule-based (AC3).
"""

import pytest

from app.config import routes
from app.models.chat import ChatState
from app.services.city import fix_chat, fix_safety
from app.services.seed_data import load_json

SAFETY = load_json("city/fix_safety.json")
KEYWORDS = SAFETY["keywords"]
POWER_LINE_KEYWORDS = SAFETY["power_line_keywords"]


def talk(state: ChatState, *messages: str) -> ChatState:
    for text in messages:
        state.add_user(text)
        fix_chat.respond(state, text)
    return state


def assert_emergency(state: ChatState, cases_dir) -> dict:
    assert state.status == "emergency"
    block = state.messages[-1].block
    assert block is not None and block["type"] == "emergency"
    data = block["data"]
    assert data["title"] == SAFETY["panel"]["title"]
    assert data["phones"][0]["number"] == "911"  # 911 always first
    assert data["phones"][1]["number"] == "916-851-8710"  # Public Works 24-hour line
    assert not cases_dir.exists() or not list(cases_dir.iterdir())
    return data


@pytest.mark.parametrize("keyword", KEYWORDS)
def test_every_keyword_triggers_emergency_without_a_file(keyword, cases_dir):
    state = talk(fix_chat.start(), f"There is a {keyword.upper()} on my street!")
    assert_emergency(state, cases_dir)


@pytest.mark.parametrize("keyword", POWER_LINE_KEYWORDS)
def test_power_line_keywords_add_the_smud_note_and_link(keyword, cases_dir):
    state = talk(fix_chat.start(), f"Help, {keyword} near the school")
    data = assert_emergency(state, cases_dir)
    assert data["power_line"] is True
    assert data["power_line_note"] == SAFETY["panel"]["power_line_extra"]
    assert data["smud_page"] == routes.SMUD_ISSUE


def test_other_emergencies_have_no_smud_note(cases_dir):
    data = assert_emergency(talk(fix_chat.start(), "big sinkhole"), cases_dir)
    assert data["power_line"] is False
    assert data["smud_page"] is None


@pytest.mark.parametrize(
    "text",
    [
        "The power lines are down on Folsom Blvd",  # one extra word inside a phrase
        "the traffic light is out at the corner",
        "I can smell some gas",
        "someone's hurt",
        "There are two fires",
        "smoke is coming out",
        "it's smoking",
        "A broken fire hydrant",  # whole word "fire": accepted false alarm, see fix_safety
        "Water-main broke!",
        "CAR CRASH",
    ],
)
def test_everyday_wording_still_matches(text):
    assert fix_safety.check_emergency(text) is not None


@pytest.mark.parametrize(
    ("text", "power_line"),
    [
        # Found in a live check: the exact phrases missed this one.
        ("a tree fell and is blocking the road", False),
        ("big branch down across our street", False),
        ("water is gushing out of a pipe near the curb", False),
        ("the stoplight at Zinfandel is dark", False),
        ("a truck crashed into the light pole", False),
        ("it smells like gas by the drain", False),
        ("a kid got hurt on the broken sidewalk", False),
        ("a wire is hanging over the sidewalk", True),
        ("a tree branch is touching the power line", True),
    ],
)
def test_word_groups_catch_everyday_danger_wording(text, power_line, cases_dir):
    emergency = fix_safety.check_emergency(text)
    assert emergency is not None, text
    assert emergency.power_line is power_line
    assert_emergency(talk(fix_chat.start(), text), cases_dir)


@pytest.mark.parametrize(
    "text",
    [
        "the tree roots lifted the sidewalk",  # tree, but nothing blocking a road
        "graffiti on the traffic signal box",  # signal, but not out or dark
        "water stain on the sound wall",  # water, but not gushing or flooding
        "my car hit a big pothole",  # "hit" is not a crash word, so pothole reports stay normal
        "trash bags dumped down the street",  # dumping is not an emergency
    ],
)
def test_word_groups_do_not_fire_on_ordinary_reports(text):
    assert fix_safety.check_emergency(text) is None


@pytest.mark.parametrize(
    "text",
    [
        "A firefighter told me about the pothole",
        "Leftover fireworks trash dumped in the park",
        "Graffiti on the wall near the campfire area",
        "I accidentally found a cracked sidewalk",
        "There is a pothole on my street",
        "",
    ],
)
def test_safe_reports_do_not_match(text):
    assert fix_safety.check_emergency(text) is None


def test_emergency_mid_flow_locks_the_chat(cases_dir):
    state = talk(fix_chat.start(), "pothole", "now there is smoke everywhere")
    assert_emergency(state, cases_dir)
    count = len(state.messages)
    talk(state, "pothole")  # only Start over leaves emergency mode
    assert state.status == "emergency"
    assert len(state.messages) == count + 1  # the user's message only, no new reply
