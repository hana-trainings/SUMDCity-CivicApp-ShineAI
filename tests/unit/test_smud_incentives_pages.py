"""Page smoke tests and card helpers for the Incentive pages (NFR-TEST-04). No network."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.components.smud_incentives import amount_label, eligibility_bullets
from app.config import routes
from app.models.smud_incentives import SearchHit
from app.services.smud import incentives_chat, incentives_live_chat

APP = str(Path(__file__).resolve().parents[2] / "app" / "streamlit_app.py")
HIT = SearchHit(
    title="SMUD Charge@Home incentive",
    url="https://www.smud.org/Going-Green/Electric-Vehicles/Charge-at-Home-application-page",
    snippet="Apply for your Charge at Home incentive with SMUD.",
)


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """AppTest runs the page in this process, so patching the service module works."""
    def fake(query, **kwargs):
        return [HIT]

    monkeypatch.setattr(incentives_chat, "search_smud", fake)
    monkeypatch.setattr(incentives_live_chat, "search_smud", fake)


def open_page(path: str) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    at.switch_page(path)
    at.run()
    return at


def all_text(at: AppTest) -> str:
    return " ".join(m.value for m in at.markdown) + " ".join(c.value for c in at.caption)


def test_finder_demo_starter_shows_program_cards():
    at = open_page(routes.SMUD_INCENTIVES)
    assert not at.exception, at.exception
    at.chat_input[0].set_value(incentives_chat.DEMO_STARTER).run()
    assert not at.exception, at.exception
    text = all_text(at)
    assert "Programs that may fit" in text
    assert "SMUD Charge@Home" in text
    assert "From smud.org" in text


def test_live_page_search_shows_results():
    at = open_page(routes.SMUD_INCENTIVES_LIVE)
    assert not at.exception, at.exception
    at.chat_input[0].set_value("EV charger rebates").run()
    assert not at.exception, at.exception
    assert "Results from smud.org" in all_text(at)


def test_amount_label():
    assert amount_label(100, 600) == "$100–$600"
    assert amount_label(125, 125) == "$125"
    assert amount_label(0, 0) == "Free resource"


def test_eligibility_bullets_are_short():
    text = "Must be a SMUD customer. Buy a Level 2 charger. Keep receipts. Extra sentence."
    assert eligibility_bullets(text) == [
        "Must be a SMUD customer.",
        "Buy a Level 2 charger.",
        "Keep receipts.",
    ]
