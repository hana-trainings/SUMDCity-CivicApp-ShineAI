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
    routes.CITY_HOME,
]


def run_page(path: str) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    if path != routes.HOME:
        at.switch_page(path)
        at.run()
    return at


@pytest.mark.parametrize("path", ALL_PAGES)
def test_page_renders(path):
    at = run_page(path)
    assert not at.exception, at.exception
    # Every page shows the demo disclaimer footer (doc 02 section 9.3).
    assert any("Not official SMUD or City software" in m.value for m in at.markdown)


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
