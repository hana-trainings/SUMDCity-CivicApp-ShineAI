"""AppTest for the Report an issue page (doc 02 S3)."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

from app.config import routes

APP = str(Path(__file__).resolve().parents[2] / "app" / "streamlit_app.py")


def open_page() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    at.switch_page(routes.SMUD_ISSUE)
    at.run()
    return at


def page_text(at: AppTest) -> str:
    return " ".join(m.value for m in at.markdown)


def test_page_shows_greeting_and_safety_strip():
    at = open_page()
    assert not at.exception, at.exception
    assert "Power line down or sparking?" in page_text(at)
    assert "dark street light" in page_text(at)


def test_downed_line_shows_emergency_panel(cases_dir):
    at = open_page()
    at.chat_input[0].set_value("downed power line").run()
    assert not at.exception, at.exception
    assert any("35 feet" in header.value for header in at.subheader)
    assert len(at.chat_input) == 0  # the normal input is hidden in emergency mode
    assert not cases_dir.exists()


def test_streetlight_message_starts_flow():
    at = open_page()
    at.chat_input[0].set_value("Streetlight out").run()
    assert not at.exception, at.exception
    assert "looks most like the light" in page_text(at)


def test_full_report_shows_confirm_card_and_receipt(cases_dir):
    at = open_page()
    answers = [
        "Streetlight out", "Hat", "skip", "Burned out", "Folsom - 95630", "4512 Hedgerow Dr",
        "skip", "public", "Street", "Sam Lee", "skip", "skip", "skip",
    ]
    for answer in answers:
        at.chat_input[0].set_value(answer).run()
    assert not at.exception, at.exception
    assert "Please check your report" in page_text(at)
    at.chat_input[0].set_value("Change something").run()
    at.chat_input[0].set_value("Phone").run()
    at.chat_input[0].set_value("916-555-1234").run()
    at.chat_input[0].set_value("Submit report").run()
    assert not at.exception, at.exception
    assert "Report saved" in page_text(at)
    assert len(list(cases_dir.glob("case_*.json"))) == 1
    # The saved JSON can be downloaded from the receipt (the hosted demo has no file access).
    labels = [element.proto.label for element in at.get("download_button")]
    assert "Download case file (JSON)" in labels
