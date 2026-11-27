"""Regression tests for the review findings on Report Issue (safety words, confirm,
city-only territory rule, date edge cases, street name casing)."""

from datetime import date

import pytest

from app.models.chat import ChatState
from app.models.smud_issue import IssueType
from app.services.smud import issue_chat, issue_safety, power_theft_flow, streetlight_flow
from app.services.smud.issue_report_types import has_change_words, is_confirm, smart_title

TODAY = date(2026, 11, 27)


def talk(state: ChatState, *messages: str) -> ChatState:
    for text in messages:
        state.add_user(text)
        issue_chat.respond(state, text)
    return state


# ---------- 1. safety word groups ----------

HAZARDS = [
    ("the power line is down", None),
    ("power lines are down", None),
    ("wire down", None),
    ("pole fell on a car", IssueType.DAMAGED_EQUIPMENT),
    ("tree fell on power line", IssueType.TREE_ON_LINE),
    ("branch touching the wires", IssueType.TREE_ON_LINE),
    ("tree on the power line", IssueType.TREE_ON_LINE),
    ("the wires are exposed", IssueType.EXPOSED_LINE),
    ("the meter is smoking", IssueType.DAMAGED_EQUIPMENT),
    ("fire at the meter", IssueType.DAMAGED_EQUIPMENT),
    ("flames", None),
    ("the power lines are lying on the ground and buzzing", IssueType.DOWNED_LINE),
    ("Street light pole knocked over, the power line is down at 123 Main St", None),
]

SAFE = [
    "streetlight out on 21st Street",
    "light is burned out",
    "broken glassware",
    "light turns on and off",
    "it's on 24 hours a day",
    "pole number 12345",
    "the light on my street is out",
    "power theft at my neighbor's house",
    "meter bypass",
    "Pole footing",
    "There is a cable running from the meter around the back.",
]


@pytest.mark.parametrize(("text", "kind"), HAZARDS)
def test_everyday_hazard_phrases_are_emergencies(text, kind):
    found = issue_safety.detect_emergency_type(text)
    assert found is not None, text
    if kind:
        assert found == kind


@pytest.mark.parametrize("text", SAFE)
def test_normal_reports_are_not_emergencies(text):
    assert issue_safety.detect_emergency_type(text) is None


def test_reviewer_repro_never_saves_a_case(cases_dir):
    state = talk(
        issue_chat.start(),
        "Street light pole knocked over, the power line is down at 123 Main St Sacramento 95814",
    )
    assert state.status == "emergency"
    assert not cases_dir.exists()


def test_answers_are_rechecked_before_submit(cases_dir, monkeypatch):
    """Defense in depth: if a hazard slipped into an answer, submit shows the panel instead."""
    state = talk(
        issue_chat.start(), "Streetlight out", "Hat", "skip", "Burned out", "Folsom - 95630",
        "4512 Hedgerow Dr", "skip", "public", "Street", "Sam", "skip", "skip", "skip",
    )
    assert state.step == "confirm"
    state.fields["additional_comments"] = "the power lines are lying on the ground"
    talk(state, "submit")
    assert state.status == "emergency"
    assert not cases_dir.exists()


# ---------- 2. confirm must be a clean yes ----------


@pytest.mark.parametrize(
    "text",
    ["yes but the phone is wrong", "yes, change the address", "submit after I fix the name"],
)
def test_yes_with_a_change_is_not_a_confirmation(text, cases_dir):
    assert not is_confirm(text)
    assert has_change_words(text)
    state = talk(
        issue_chat.start(), "Streetlight out", "Hat", "skip", "Burned out", "Folsom - 95630",
        "4512 Hedgerow Dr", "skip", "public", "Street", "Sam", "skip", "skip", "skip", text,
    )
    assert state.step == "change"
    assert not cases_dir.exists()


@pytest.mark.parametrize("text", ["yes", "Submit report", "submit", "that's correct", "yes please"])
def test_clean_confirmations(text):
    assert is_confirm(text)


# ---------- 3. street names are not city names ----------


def test_roseville_road_in_north_highlands_submits(cases_dir):
    state = talk(
        issue_chat.start(), "Streetlight out", "Hat", "skip", "Burned out",
        "5000 Roseville Rd, North Highlands, CA 95660", "skip", "public", "Street", "Sam",
        "skip", "skip", "skip", "submit",
    )
    assert state.status == "complete", state.messages[-1].content
    assert len(list(cases_dir.glob("case_*.json"))) == 1


def test_lincoln_avenue_in_sacramento_theft_submits(cases_dir):
    state = talk(
        issue_chat.start(), "power theft", "yesterday", "skip",
        "100 Lincoln Ave, Sacramento, CA 95814", "home",
        "A cable runs from the meter to the shed next door.", "no", "submit",
    )
    assert state.status == "complete", state.messages[-1].content


def test_roseville_city_still_refused():
    state = talk(
        issue_chat.start(), "Streetlight out", "Hat", "skip", "Burned out",
        "100 Main St, Roseville, CA 95814",
    )
    assert state.step == "city_zip"
    assert "service area" in state.messages[-1].content


# ---------- 4-6. dates ----------


def test_relative_date_respects_min_year():
    dates, problem = power_theft_flow.parse_incident_date("999 weeks ago", TODAY)
    assert dates == [] and "2013" in problem


def test_two_digit_year_in_the_past():
    dates, problem = power_theft_flow.parse_incident_date("3/5/99", TODAY)
    assert dates == []  # 1999 is before the schema's minimum year
    assert "future" not in problem
    assert power_theft_flow.parse_incident_date("3/15/24", TODAY)[0] == [date(2024, 3, 15)]


def test_ambiguous_date_keeps_chips_and_understands_first_one():
    state = talk(issue_chat.start(), "power theft", "02/03/2026", "hmm")
    assert [c.label for c in state.messages[-1].choices] == ["February 3, 2026", "March 2, 2026"]
    talk(state, "the first one")
    assert state.fields["incident_date"] == "02/03/2026"
    assert "_date_options" not in state.fields
    assert state.step == "offender_name"


def test_second_one_picks_the_other_reading():
    state = talk(issue_chat.start(), "power theft", "02/03/2026", "second")
    assert state.fields["incident_date"] == "03/02/2026"


# ---------- 7. street name casing ----------


def test_ordinal_and_mixed_case_street_names():
    assert streetlight_flow.parse_address("1200 21st Street")["street_name"] == "21st"
    assert streetlight_flow.parse_address("1200 21st street")["street_name"] == "21st"
    assert streetlight_flow.parse_address("5 McClellan Way")["street_name"] == "McClellan"
    assert streetlight_flow.parse_address("5 hedgerow dr")["street_name"] == "Hedgerow"
    assert smart_title("north highlands") == "North Highlands"
