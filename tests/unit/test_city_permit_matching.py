"""CITY-303: find the project from what the user types (no AI)."""

import pytest

from app.services.city import permit_chat, permits


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("I want to put up a patio roof", ["patio_cover"]),
        ("Building a PERGOLA this summer", ["patio_cover"]),
        ("We need a new storage shed", ["shed"]),
        ("replacing the hot water heater", ["water_heater"]),
        ("Our AC unit died", ["hvac"]),
        ("thinking about solar panels", ["solar"]),
        ("adding a granny flat in the back", ["adu"]),
        ("I want a shed and a fence", ["shed", "fence"]),
        ("I want to paint my bedroom", []),
    ],
)
def test_match_project_examples(text, expected):
    assert [p.id for p in permits.match_project(text)] == expected


def test_whole_words_only():
    # "fence" must not match inside "defenceless"; "solar" not inside "solaris".
    assert permits.match_project("a defenceless solaris") == []


def test_one_match_moves_to_the_next_step():
    state = permit_chat.start()
    permit_chat.respond(state, "patio roof")
    assert state.step == "question"
    assert state.data["project_id"] == "patio_cover"


def test_several_matches_show_did_you_mean_chips():
    state = permit_chat.start()
    permit_chat.respond(state, "a shed and a fence")
    last = state.messages[-1]
    assert "Did you mean" in last.content
    assert [c.value for c in last.choices] == ["project:shed", "project:fence", "Something else"]


def test_no_match_lists_every_project_without_ai():
    state = permit_chat.start()  # no OpenAI key in tests, so no AI call is possible
    permit_chat.respond(state, "a tree house")
    last = state.messages[-1]
    assert "I don't have that project yet." in last.content
    values = [c.value for c in last.choices]
    assert values[-1] == "Something else"
    assert len(values) == len(permits.list_projects()) + 1


def test_project_chip_starts_that_project():
    state = permit_chat.start()
    permit_chat.respond(state, "project:solar")
    assert state.data["project_id"] == "solar"
    assert state.messages[-1].block["type"] == "permit_answer"
