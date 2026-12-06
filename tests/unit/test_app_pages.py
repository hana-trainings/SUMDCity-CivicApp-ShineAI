"""Smoke tests: every page renders without errors, with no OpenAI key (NFR-TEST-04)."""

from html import escape
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.components.layout import CHAT_DISCLAIMER, CITY_CHAT_DISCLAIMER
from app.config import routes

APP = str(Path(__file__).resolve().parents[2] / "app" / "streamlit_app.py")
ALL_PAGES = [
    routes.HOME,
    routes.SMUD_BILL,
    routes.SMUD_ISSUE,
    routes.SMUD_INCENTIVES,
    routes.SMUD_INCENTIVES_LIVE,
    routes.SMUD_EQUIPMENT,
    routes.CITY_FIX,
    routes.CITY_GREEN,
    routes.CITY_PERMIT,
    routes.CITY_GRANT,
]
CITY_PAGES = [routes.CITY_FIX, routes.CITY_GREEN, routes.CITY_PERMIT, routes.CITY_GRANT]


def run_page(path: str) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    if path != routes.HOME:
        at.switch_page(path)
        at.run()
    return at


CHAT_PAGES = [
    routes.SMUD_BILL,
    routes.SMUD_ISSUE,
    routes.SMUD_INCENTIVES,
    routes.SMUD_INCENTIVES_LIVE,
    routes.SMUD_EQUIPMENT,
]
DISCLAIMER = "Not official SMUD or City software"
# City chat pages show CITY_CHAT_DISCLAIMER under the input instead (CITY-007).
CITY_DISCLAIMER = "Not official City of Rancho Cordova software"
CITY_CHAT_PAGES = [routes.CITY_GREEN, routes.CITY_FIX, routes.CITY_PERMIT, routes.CITY_GRANT]


def html_texts(at: AppTest) -> list[str]:
    """Text of st.html elements (the chat page disclaimer line is one)."""
    return [element.proto.body for element in at.get("html")]


@pytest.mark.parametrize("path", ALL_PAGES)
def test_page_renders(path):
    at = run_page(path)
    assert not at.exception, at.exception
    # Every page shows the demo disclaimer (doc 02 section 9.3).
    texts = [m.value for m in at.markdown] + html_texts(at)
    expected = CITY_DISCLAIMER if path in CITY_CHAT_PAGES else DISCLAIMER
    assert any(expected in text for text in texts)


@pytest.mark.parametrize("path", CHAT_PAGES + CITY_CHAT_PAGES)
def test_chat_pages_show_one_line_disclaimer_not_the_footer_box(path):
    # The footer box used to sit between the conversation and the input (doc 02 section 7).
    at = run_page(path)
    assert any("ca-chat-disclaimer" in text for text in html_texts(at))
    assert not any(DISCLAIMER in m.value for m in at.markdown)


def test_home_lists_all_smud_tools():
    at = run_page(routes.HOME)
    text = " ".join(m.value for m in at.markdown)
    for title in [
        "Bill comparison",
        "Report an issue",
        "Incentive finder",
        "Incentive live search",
        "Equipment advisor",
    ]:
        assert title in text


def test_home_lists_all_city_tools_as_cards():
    at = run_page(routes.HOME)
    text = " ".join(m.value for m in at.markdown)
    assert "Rancho Cordova" in " ".join(h.value for h in at.subheader)
    for title in [
        "Report a street problem",
        "Recycling helper",
        "Permit helper",
        "Grant navigator",
    ]:
        assert title in text
    keys = {block.key for block in at.get("flex_container")}
    for key in ["fix", "green", "permit", "grant"]:
        assert f"card-city-{key}" in keys


@pytest.mark.parametrize(
    ("path", "feature", "greeting"),
    [
        # These were coming-soon pages until CITY-301 and CITY-401 built them.
        (routes.CITY_PERMIT, "Permit helper", "What are you planning?"),
        (routes.CITY_GRANT, "Grant navigator", "What would you like to do?"),
    ],
)
def test_student_city_pages_greet_instead_of_coming_soon(path, feature, greeting):
    at = run_page(path)
    assert not at.exception, at.exception
    assert at.title[0].value == feature
    texts = [m.value for m in at.markdown]
    assert any(greeting in text for text in texts)
    assert not any("is on the way." in text for text in texts)


@pytest.mark.parametrize("path", CITY_PAGES)
def test_city_pages_show_data_freshness_with_tooltip(path):
    # doc 04 section 3.3: date from the data file, tooltip says it may have changed.
    at = run_page(path)
    caption = next(c for c in at.caption if "Data last refreshed" in c.value)
    assert "Data last refreshed: Nov 27, 2026" in caption.value
    assert "copied from official City pages on Nov 27, 2026" in caption.help
    assert "call the City before you rely on it" in caption.help


def _chat_app(disclaimer: str | None) -> None:
    """A tiny page with one chat panel, to check which disclaimer sits under the input."""
    from app.components.chat import chat_panel
    from app.models.chat import ChatState

    def start() -> ChatState:
        state = ChatState()
        state.add_assistant("Hi! What can I help with?")
        return state

    def respond(state: ChatState, text: str) -> None:
        state.add_assistant("Thanks.")

    if disclaimer is None:
        chat_panel("demo_chat", start, respond, uses_llm=False)
    else:
        chat_panel("demo_chat", start, respond, uses_llm=False, disclaimer=disclaimer)


@pytest.mark.parametrize(
    ("disclaimer", "expected", "absent"),
    [
        (None, CHAT_DISCLAIMER, CITY_CHAT_DISCLAIMER),  # SMUD default unchanged
        (CITY_CHAT_DISCLAIMER, CITY_CHAT_DISCLAIMER, CHAT_DISCLAIMER),
    ],
)
def test_chat_panel_disclaimer_line(disclaimer, expected, absent):
    at = AppTest.from_function(_chat_app, args=(disclaimer,), default_timeout=30)
    at.run()
    assert not at.exception, at.exception
    bodies = html_texts(at)
    # The line is drawn with st.html, so it is HTML-escaped ("aren't" -> "aren&#x27;t").
    assert any(escape(expected) in body for body in bodies)
    assert not any(escape(absent) in body for body in bodies)


def test_city_chat_disclaimer_text_matches_doc_04():
    assert CITY_CHAT_DISCLAIMER == (
        "Educational demo. Not official City of Rancho Cordova software. "
        "Demo reference numbers are not real and nothing is sent to the City."
    )
