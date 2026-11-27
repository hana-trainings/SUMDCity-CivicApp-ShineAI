"""Equipment Advisor chat: parsing and flow (SMUD-601 AC1, AC2)."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.config import routes
from app.services.smud import equipment_chat as chat
from app.services.smud.equipment_chat import DEMO_STARTER

APP = str(Path(__file__).resolve().parents[2] / "app" / "streamlit_app.py")


def say(state, text: str) -> None:
    """What chat_panel does: add the user's message, then call respond."""
    state.add_user(text)
    chat.respond(state, text)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (DEMO_STARTER, ["clothes_dryer", "ev_charger"]),
        ("pool pump and water heater", ["water_heater", "pool_pump"]),
        ("the dishwasher", ["dishwasher"]),
        ("dish washer", ["dishwasher"]),
        ("washer", ["clothes_washer"]),
        ("ev_charger, clothes_washer", ["clothes_washer", "ev_charger"]),
        ("my fridge", []),
    ],
)
def test_parse_appliances(text, expected):
    assert sorted(chat.parse_appliances(text)) == sorted(expected)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (DEMO_STARTER, True),
        ("Yes", True),
        ("No", False),
        ("around 7:30 pm", True),
        ("at 10 PM", False),
        ("after 8 pm", False),
        ("before 5 pm", False),
        ("6 PM on weekends", False),
        ("overnight", False),
        ("I'm not sure", None),
        ("dryer", None),
    ],
)
def test_parse_runs_at_peak(text, expected):
    assert chat.parse_runs_at_peak(text) is expected


def test_start_offers_appliance_chips_and_demo_starter():
    state = chat.start()
    greeting = state.messages[0]
    assert greeting.multi_select
    values = [choice.value for choice in greeting.choices]
    assert "ev_charger" in values and "pool_pump" in values
    assert DEMO_STARTER in values


def test_demo_starter_goes_straight_to_results():
    state = chat.start()
    say(state, DEMO_STARTER)
    last = state.messages[-1]
    assert state.status == "reported"
    assert last.block["type"] == chat.RESULT_BLOCK
    assert last.block["data"]["total_monthly_savings"] > 0
    ids = {row["appliance_id"] for row in last.block["data"]["appliances"]}
    assert ids == {"ev_charger", "clothes_dryer"}


def test_asks_peak_question_with_chips_when_unclear():
    state = chat.start()
    say(state, "clothes_dryer, pool_pump")
    question = state.messages[-1]
    assert state.step == "peak"
    assert [c.value for c in question.choices] == ["Yes", "No"]
    assert "5 PM to 8 PM" in question.content
    say(state, "Yes")
    assert state.status == "reported"
    assert state.messages[-1].block["data"]["total_monthly_savings"] > 0


def test_not_at_peak_gives_zero_and_friendly_message():
    state = chat.start()
    say(state, "water heater")
    say(state, "No")
    last = state.messages[-1]
    assert "already off peak" in last.content
    assert last.block["data"]["total_monthly_savings"] == 0


def test_no_appliance_asks_again():
    state = chat.start()
    say(state, "hello")
    assert state.status == "collecting"
    assert "didn't catch" in state.messages[-1].content
    assert state.messages[-1].multi_select


def test_can_ask_again_after_results():
    state = chat.start()
    say(state, DEMO_STARTER)
    say(state, "dishwasher")
    assert state.status == "collecting"
    assert state.fields == {"appliances": ["dishwasher"]}
    say(state, "yes")
    ids = [row["appliance_id"] for row in state.messages[-1].block["data"]["appliances"]]
    assert ids == ["dishwasher"]


def test_page_shows_results_for_demo_starter():
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    at.switch_page(routes.SMUD_EQUIPMENT)
    at.run()
    assert not at.exception, at.exception
    at.chat_input[0].set_value(DEMO_STARTER).run()
    assert not at.exception, at.exception
    assert [m.label for m in at.metric] == ["Total monthly savings"]
    assert at.metric[0].value == "$119.88"
    assert len(at.dataframe) == 1
