"""CITY-301: Permit helper page smoke tests. No network."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.config import routes
from app.services.city import permit_chat

APP = str(Path(__file__).resolve().parents[2] / "app" / "streamlit_app.py")


def open_page() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    at.switch_page(routes.CITY_PERMIT)
    at.run()
    return at


def all_text(at: AppTest) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption]
    parts += [element.proto.body for element in at.get("html")]
    return " ".join(parts)


@pytest.mark.parametrize("with_key", [False, True])
def test_page_renders_greeting_with_and_without_a_key(monkeypatch, with_key):
    if with_key:
        monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    at = open_page()
    assert not at.exception, at.exception
    assert at.title[0].value == "Permit helper"
    text = all_text(at)
    assert "What are you planning?" in text
    assert "Data last refreshed: Nov 27, 2026" in text
    assert "Not official City of Rancho Cordova software" in text


def test_typed_project_shows_an_answer_card_from_data():
    at = open_page()
    at.chat_input[0].set_value("new water heater").run()
    assert not at.exception, at.exception
    text = all_text(at)
    assert "Water heater replacement" in text
    assert "Preliminary information only" in text


def test_start_and_greeting_chips():
    state = permit_chat.start()
    assert state.step == "project"
    labels = [c.label for c in state.messages[0].choices]
    assert labels == ["Patio cover", "ADU", "Water heater", "Solar panels", "Something else"]


def test_start_over_chip_resets_the_chat():
    state = permit_chat.start()
    permit_chat.respond(state, "water heater")
    permit_chat.respond(state, permit_chat.START_OVER)
    assert len(state.messages) == 1 and state.fields == {} and state.step == "project"
