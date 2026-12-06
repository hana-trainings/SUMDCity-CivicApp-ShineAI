"""CITY-403: eligibility questions, one per turn, chips from the data."""

from app.services.city import grant_chat, grants
from app.services.seed_data import load_json


def labels(state):
    return [c.label for c in state.messages[-1].choices]


def test_full_chip_path():
    state = grant_chat.start()
    grant_chat.respond(state, "Find funding")
    assert "What kind of group" in state.messages[-1].content
    assert "Nonprofit 501(c)(3)" in labels(state)
    for chip in ["Nonprofit 501(c)(3)", "Yes", "Sports", "Yes", "Up to 5,000 dollars"]:
        grant_chat.respond(state, chip)
    assert state.fields["answers"] == {
        "org_type": "nonprofit",
        "benefits_rc": "yes",
        "purpose": "Sports",
        "free_and_open": "yes",
        "amount": "up_to_5000",
    }
    assert state.messages[-1].block["type"] == "grant_programs"


def test_chip_lists_come_from_the_data():
    raw = {q["id"]: q for q in load_json("city/grants.json")["questions"]}
    org = next(q for q in grants.questions() if q.id == "org_type")
    assert list(grants.question_chips(org)) == list(raw["org_type"]["chips"])
    purpose = next(q for q in grants.questions() if q.id == "purpose")
    ceif = grants.get_program("ceif")
    assert list(grants.question_chips(purpose)) == [*ceif.criteria, "Something else"]


def test_one_sentence_fills_several_answers():
    found = grants.fill_from_text("We're a Kiwanis club helping kids in Rancho Cordova", {})
    assert found["org_type"] == "service_organization"  # longest phrase wins over "club"
    assert found["purpose"] == "Children and Youth"
    assert found["benefits_rc"] == "yes"


def test_amount_from_text():
    assert grants.fill_from_text("we need $12,000", {})["amount"] == "over_10000"
    assert grants.fill_from_text("about 4000 dollars", {})["amount"] == "up_to_5000"


def test_never_asks_twice_and_progress_shows():
    state = grant_chat.start()
    grant_chat.respond(state, "We are a nonprofit")  # fills org_type
    assert state.step == "question"
    assert state.data["question_id"] != "org_type"
    assert state.data["progress"] == "Question 2 of 5"


def test_unclear_answer_asks_again():
    state = grant_chat.start()
    grant_chat.respond(state, "Find funding")
    grant_chat.respond(state, "hmm")
    assert state.data["question_id"] == "org_type"
    assert "Please pick one of the answers" in state.messages[-1].content


def test_start_over_clears_answers():
    state = grant_chat.start()
    grant_chat.respond(state, "We are a nonprofit")
    grant_chat.respond(state, grant_chat.START_OVER)
    assert state.fields == {} and len(state.messages) == 1
