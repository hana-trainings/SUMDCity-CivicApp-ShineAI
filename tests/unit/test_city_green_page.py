"""Recycling helper page smoke tests (doc 02 screen S10). No OpenAI key, no network."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

from app.config import routes

APP = str(Path(__file__).resolve().parents[2] / "app" / "streamlit_app.py")


def open_page() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    at.switch_page(routes.CITY_GREEN)
    at.run()
    return at


def all_text(at: AppTest) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption]
    parts += [element.proto.body for element in at.get("html")]
    return " ".join(parts)


def test_page_shows_title_greeting_and_freshness():
    at = open_page()
    assert not at.exception, at.exception
    assert at.title[0].value == "Recycling helper"
    text = all_text(at)
    assert "What item do you have?" in text
    assert "Data last refreshed: Nov 27, 2026" in text


def test_typed_item_gets_an_answer_from_data():
    at = open_page()
    at.chat_input[0].set_value("pizza box").run()
    assert not at.exception, at.exception
    assert "Organics (green cart)" in all_text(at)
