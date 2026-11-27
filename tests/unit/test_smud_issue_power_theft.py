"""Power theft flow tests (SMUD-304, SMUD-305)."""

import json
from datetime import date, timedelta

import pytest

from app.models.chat import ChatState
from app.services.smud import issue_chat, power_theft_flow

TODAY = date(2026, 11, 27)


def talk(state: ChatState, *messages: str) -> ChatState:
    for text in messages:
        state.add_user(text)
        issue_chat.respond(state, text)
    return state


def to_contact_step() -> ChatState:
    return talk(
        issue_chat.start(),
        "Power theft",
        "yesterday",
        "I don't know",
        "4041 Iron Bird Dr, Folsom, CA 95630",
        "Business",
        "There is a cable running from the meter around the back.",
    )


def test_no_contact_goes_straight_to_confirm_and_submits(cases_dir):
    state = to_contact_step()
    assert state.step == "contact_permission"
    talk(state, "no")
    assert state.step == "confirm"
    assert "phone" not in state.messages[-1].content.lower()
    talk(state, "submit")
    assert state.status == "complete"
    record = json.loads(next(cases_dir.glob("case_*.json")).read_text(encoding="utf-8"))
    report = record["report"]
    assert record["report_type"] == "power_theft"
    assert report["contact_permission"] == "no"
    assert report["reporter_contact"] is None
    assert report["offender_name"] == "unknown"
    assert report["incident_date"] == (date.today() - timedelta(days=1)).strftime("%m/%d/%Y")


def test_natural_no_contact_phrase():
    state = to_contact_step()
    talk(state, "please don't contact me")
    assert state.step == "confirm"


def test_yes_contact_asks_method_then_value():
    state = talk(to_contact_step(), "yes", "phone")
    assert state.step == "reporter_contact"
    talk(state, "916 555 1234")
    assert state.step == "confirm"
    assert state.fields["reporter_contact"] == "9165551234"


def test_one_line_address_fills_address_steps():
    state = talk(
        issue_chat.start(), "power theft", "yesterday", "skip", "4041 iron bird dr, folsom, 95630"
    )
    assert state.fields["address_line1"].lower() == "4041 iron bird dr"
    assert state.fields["city"] == "Folsom"
    assert state.fields["zip_code"] == "95630"
    assert state.step == "location_type"


def test_step_by_step_address():
    state = talk(
        issue_chat.start(), "power theft", "March 5, 2026", "skip", "4041 Iron Bird Dr",
        "Apt 2", "Folsom", "95630",
    )
    assert state.fields["address_line2"] == "Apt 2"
    assert state.step == "location_type"


def test_out_of_territory_zip_is_refused(cases_dir):
    state = talk(
        issue_chat.start(), "power theft", "yesterday", "skip", "100 Main St", "skip",
        "Roseville", "95678",
    )
    assert state.step == "zip_code"
    assert "service area" in state.messages[-1].content
    assert not cases_dir.exists()


def test_ambiguous_date_is_confirmed():
    state = talk(issue_chat.start(), "power theft", "02/03/2016")
    assert state.step == "incident_date"
    labels = [c.label for c in state.messages[-1].choices]
    assert labels == ["February 3, 2016", "March 2, 2016"]
    talk(state, "March 2, 2016")
    assert state.fields["incident_date"] == "03/02/2016"
    assert state.step == "offender_name"


def test_future_date_is_rejected():
    state = talk(issue_chat.start(), "power theft", "12/25/2099")
    assert state.step == "incident_date"
    assert "future" in state.messages[-1].content


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("yesterday", [date(2026, 11, 26)]),
        ("3 days ago", [date(2026, 11, 24)]),
        ("March 5, 2026", [date(2026, 3, 5)]),
        ("jan 5th", [date(2026, 1, 5)]),
        ("the 5th of march", [date(2026, 3, 5)]),
        ("03/15/2026", [date(2026, 3, 15)]),
        ("02/03/2016", [date(2016, 2, 3), date(2016, 3, 2)]),
        ("Dec 20", [date(2025, 12, 20)]),  # no year and would be in the future: last year
    ],
)
def test_parse_incident_date(text, expected):
    assert power_theft_flow.parse_incident_date(text, TODAY)[0] == expected


def test_year_bounds_from_schema():
    dates, problem = power_theft_flow.parse_incident_date("01/15/2005", TODAY)
    assert dates == [] and "2013" in problem


def test_unreadable_date_soft_message():
    dates, problem = power_theft_flow.parse_incident_date("a while back", TODAY)
    assert dates == [] and "yesterday" in problem
