"""SMUD-201 to 203: the Bill comparison page runs end to end (AppTest, no OpenAI)."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

from app.config import routes
from app.services.smud import bill_chat

APP = str(Path(__file__).resolve().parents[2] / "app" / "streamlit_app.py")


def open_bill_page() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    at.switch_page(routes.SMUD_BILL)
    at.run()
    return at


def test_page_shows_uploader_expander_and_greeting():
    at = open_bill_page()
    assert not at.exception
    assert at.expander[0].label == "Have a PDF bill? Upload it"
    assert any("compare your SMUD bill" in m.value for m in at.markdown)


def test_demo_starter_shows_results():
    at = open_bill_page()
    at.chat_input[0].set_value(bill_chat.DEMO_STARTER).run()
    assert not at.exception, at.exception
    labels = [m.label for m in at.metric]
    assert labels == ["Your cost per kWh", "vs ZIP 95814 average", "vs similar homes"]
    assert at.metric[0].value == "$0.193"
    assert "above" in at.metric[1].delta
    captions = " ".join(c.value for c in at.caption)
    assert "aggregated, anonymized" in captions  # privacy note
    assert "illustrative" in captions  # estimate note


def test_small_zip_group_and_second_comparison():
    at = open_bill_page()
    at.chat_input[0].set_value(
        "My bill was $90 for 500 kWh, ZIP 95811, condo 900 sqft, 2 people"
    ).run()
    assert not at.exception, at.exception
    assert at.metric[1].value == "Too small to share"
    assert "ZIP group too small to share" in " ".join(c.value for c in at.caption)
    # New numbers re-run the comparison; two result cards must not clash.
    at.chat_input[0].set_value("what if it was 700 kWh").run()
    assert not at.exception, at.exception
    assert len(at.metric) == 6
