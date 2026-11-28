"""AppTest for the Report a street problem page (RanchoFix, doc 02 S9). Offline, no API key."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

from app.config import routes

APP = str(Path(__file__).resolve().parents[2] / "app" / "streamlit_app.py")


def open_page() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    at.switch_page(routes.CITY_FIX)
    at.run()
    return at


def page_text(at: AppTest) -> str:
    return " ".join(m.value for m in at.markdown)


def test_page_shows_title_greeting_chips_and_photo_input():
    at = open_page()
    assert not at.exception, at.exception
    assert at.title[0].value == "Report a street problem"
    assert "street problem in Rancho Cordova" in page_text(at)
    chips = at.get("button_group")[0].proto.options
    labels = [option.content for option in chips]
    assert labels == ["Pothole", "Sidewalk", "Graffiti", "Illegal dumping", "Something else"]
    assert any(expander.label == "Add a photo" for expander in at.expander)
    assert any("Data last refreshed" in caption.value for caption in at.caption)


def test_start_over_clears_chat_and_gives_a_new_photo_widget():
    at = open_page()
    first_token = at.session_state["city_fix"].data["photo_token"]
    at.chat_input[0].set_value("pothole").run()
    assert len(at.session_state["city_fix"].messages) > 1
    at.button(key="city_fix_reset").click().run()
    assert not at.exception, at.exception
    state = at.session_state["city_fix"]
    assert len(state.messages) == 1  # only the greeting is left
    assert state.data["photo_token"] != first_token  # new key = empty photo widget


def test_emergency_hides_the_input_and_shows_911_first(cases_dir):
    at = open_page()
    at.chat_input[0].set_value("There is a sinkhole in the road").run()
    assert not at.exception, at.exception
    assert any(header.value == "Stay safe first" for header in at.subheader)
    assert len(at.chat_input) == 0  # the normal input is hidden in emergency mode
    bodies = " ".join(element.proto.body for element in at.get("html"))
    assert bodies.index("911") < bodies.index("916-851-8710")
    assert not cases_dir.exists()


def test_downed_power_line_links_to_smud_report_issue(cases_dir):
    at = open_page()
    at.chat_input[0].set_value("power line down and sparking").run()
    assert not at.exception, at.exception
    assert "SMUD's job" in page_text(at)
    links = [element.proto.page for element in at.get("page_link")]
    assert any("smud_report_issue" in link for link in links)
