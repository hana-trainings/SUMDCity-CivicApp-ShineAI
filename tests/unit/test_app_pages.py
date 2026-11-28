"""Smoke tests: every page renders without errors, with no OpenAI key (NFR-TEST-04)."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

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


def html_texts(at: AppTest) -> list[str]:
    """Text of st.html elements (the chat page disclaimer line is one)."""
    return [element.proto.body for element in at.get("html")]


@pytest.mark.parametrize("path", ALL_PAGES)
def test_page_renders(path):
    at = run_page(path)
    assert not at.exception, at.exception
    # Every page shows the demo disclaimer (doc 02 section 9.3).
    texts = [m.value for m in at.markdown] + html_texts(at)
    assert any(DISCLAIMER in text for text in texts)


@pytest.mark.parametrize("path", CHAT_PAGES)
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
    ("path", "feature"),
    [
        (routes.CITY_FIX, "Report a street problem"),
        (routes.CITY_GREEN, "Recycling helper"),
        (routes.CITY_PERMIT, "Permit helper"),
        (routes.CITY_GRANT, "Grant navigator"),
    ],
)
def test_city_pages_show_coming_soon_with_feature_name(path, feature):
    at = run_page(path)
    assert not at.exception, at.exception
    assert at.title[0].value == feature
    assert any(f"{feature} is on the way." in m.value for m in at.markdown)
