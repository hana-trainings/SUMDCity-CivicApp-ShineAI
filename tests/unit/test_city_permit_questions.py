"""CITY-305: follow-up questions from the data decide the result in Python."""

import pytest

from app.services.city import permit_chat, permits


def patio():
    return permits.get_project("patio_cover")


@pytest.mark.parametrize(
    ("chip", "expected"),
    [
        ("No", "no"),  # under 120 sq ft
        ("Yes", "yes"),  # over 120 sq ft
        ("Not sure", "depends"),  # never "no permit"
    ],
)
def test_patio_cover_answers(chip, expected):
    outcome = permits.outcome_for_chip(patio(), "over_120", chip)
    assert permits.decide_permit(patio(), {"over_120": outcome}) == expected


def test_not_sure_is_depends_even_if_the_data_says_otherwise():
    assert permits.outcome_for_chip(patio(), "over_120", "not sure") == "depends"


def test_unanswered_question_is_depends():
    assert permits.decide_permit(patio(), {}) == "depends"


def test_yes_and_no_projects_skip_the_questions():
    water_heater = permits.get_project("water_heater")
    assert permits.decide_permit(water_heater, {}) == "yes"
    state = permit_chat.start()
    permit_chat.respond(state, "water heater")
    assert state.step == "answered"
    assert state.messages[-1].block["badge"] == "Permit likely required"


def test_chat_asks_one_question_with_chips_then_answers():
    state = permit_chat.start()
    permit_chat.respond(state, "Patio cover")
    question = state.messages[-1]
    assert "120 square feet" in question.content
    assert [c.label for c in question.choices] == ["Yes", "No", "Not sure"]
    assert state.data["progress"] == "Question 1 of 1"
    permit_chat.respond(state, "Not sure")
    assert state.fields["answers"] == {"over_120": "depends"}
    assert state.messages[-1].block["badge"] == "Depends, check with the City"


def test_roof_chip_labels_map_to_outcomes():
    roof = permits.get_project("roof")
    assert permits.outcome_for_chip(roof, "small_repair", "Yes, a small repair") == "no"
    assert permits.outcome_for_chip(roof, "small_repair", "No, a re-roof or bigger repair") == "yes"


def test_an_unclear_answer_asks_again():
    state = permit_chat.start()
    permit_chat.respond(state, "fence")
    permit_chat.respond(state, "hmm")
    assert state.step == "question"
    assert "Please pick one of the answers" in state.messages[-1].content
