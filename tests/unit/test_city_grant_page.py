"""CITY-401: Grant navigator page smoke tests. No network."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.config import routes
from app.services.city import grant_chat, grants

APP = str(Path(__file__).resolve().parents[2] / "app" / "streamlit_app.py")


def open_page() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    at.switch_page(routes.CITY_GRANT)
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
    assert at.title[0].value == "Grant navigator"
    text = all_text(at)
    assert "I help community groups explore City of Rancho Cordova funding." in text
    assert "Data last refreshed: Nov 27, 2026" in text


def test_about_ceif_expander_uses_the_data():
    at = open_page()
    assert at.expander[0].label == "About CEIF"
    summary = grants.get_program("ceif").summary
    assert any(summary in m.value for m in at.expander[0].markdown)


def test_greeting_chips():
    state = grant_chat.start()
    assert [c.label for c in state.messages[0].choices] == [
        "Find funding",
        "Am I eligible?",
        "Help me write a proposal",
    ]


def test_one_sentence_in_the_page_shows_the_ranked_programs():
    at = open_page()
    at.chat_input[0].set_value(
        "We are a nonprofit in Rancho Cordova, a free and open youth soccer day, about $3,000"
    ).run()
    assert not at.exception, at.exception
    text = all_text(at)
    assert "how your project may fit each City program" in text
    assert "Community Micro Grant Program" in text
