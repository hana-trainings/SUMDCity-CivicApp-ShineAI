"""RanchoFix review and edit tests (CITY-105). Offline; nothing is saved before Submit."""

from io import BytesIO
from pathlib import Path

from PIL import Image
from streamlit.testing.v1 import AppTest

from app.config import routes
from app.models.chat import ChatState
from app.services.city import fix_chat

APP = str(Path(__file__).resolve().parents[2] / "app" / "streamlit_app.py")


def talk(state: ChatState, *messages: str) -> ChatState:
    for text in messages:
        state.add_user(text)
        fix_chat.respond(state, text)
    return state


def to_review(first: str = "There is a big pothole on my street", where="Main St 95670"):
    state = talk(fix_chat.start(), first, where)
    while state.step != "review":  # skip every optional question
        talk(state, "Skip")
    return state


def rows(state: ChatState) -> dict[str, str]:
    block = state.messages[-1].block
    assert block is not None and block["type"] == "fix_review"
    return dict(block["rows"])


def test_review_card_shows_every_field_and_saves_nothing(cases_dir):
    state = to_review()
    shown = rows(state)
    assert shown["Problem"] == "Pothole or road damage"
    assert shown["Department"] == "Public Works"  # from fix_categories.json
    assert shown["Description"] == "There is a big pothole on my street"
    assert shown["Where"] == "Main St 95670"
    assert shown["Contact"] == "No contact"
    assert [c.label for c in state.messages[-1].choices] == [
        "Submit request",
        "Edit description",
        "Start over",
    ]
    assert state.messages[-1].block["has_photo"] is False
    assert not cases_dir.exists()  # nothing saved before Submit request


def test_unconfirmed_department_says_city_staff_will_confirm():
    state = to_review("Someone left an abandoned couch and dumped trash bags")
    assert "City staff will confirm the department" in rows(state)["Department"]


def test_review_shows_area_note_details_and_contact():
    state = talk(fix_chat.start(), "pothole", "Deep hole", "Bradshaw Rd 95827")
    talk(state, "About a tire", "Skip", "Sam", "sam@example.com")
    shown = rows(state)
    assert shown["Where"] == "Bradshaw Rd 95827"
    assert shown["City area"].startswith("Part of that ZIP is outside")
    assert shown["About how big is it?"] == "About a tire"
    assert "Is it in a traffic lane?" not in shown  # skipped answers are left out
    assert shown["Contact"] == "Sam, sam@example.com"


def test_zip_is_added_to_the_place_when_typed_separately():
    state = talk(fix_chat.start(), "pothole", "Deep hole", "Main St", "95670")
    while state.step != "review":
        talk(state, "Skip")
    assert rows(state)["Where"] == "Main St, 95670"


def test_edit_description_replaces_it_with_the_next_message():
    state = to_review()
    talk(state, "edit")
    assert state.step == "edit_description"
    talk(state, "A deep hole next to the bus stop")
    assert state.fields["description"] == "A deep hole next to the bus stop"
    assert rows(state)["Description"] == "A deep hole next to the bus stop"
    old_cards = [m for m in state.messages if m.block and m.block["type"] == "fix_review_old"]
    assert len(old_cards) == 1  # only the newest card keeps the styled key


def test_keep_the_current_description():
    state = to_review()
    talk(state, "edit", "keep")
    assert rows(state)["Description"] == "There is a big pothole on my street"


def test_edited_description_still_goes_through_the_safety_gate(cases_dir):
    state = to_review()
    talk(state, "edit", "Actually a water main is gushing")
    assert state.status == "emergency"
    assert state.fields["description"] == "There is a big pothole on my street"
    assert not cases_dir.exists()


def test_start_over_chip_resets_chat_and_photo_key():
    state = to_review()
    token = state.data["photo_token"]
    talk(state, "start over")
    assert len(state.messages) == 1 and state.fields == {}
    assert state.data["photo_token"] != token


def test_other_text_at_review_asks_again():
    state = to_review()
    talk(state, "hmm")
    assert "Submit request" in state.messages[-1].content
    assert state.step == "review"


def test_photo_flag_on_the_review_card(fake_llm, fake_moderation):
    fake_llm.replies.append(
        {"label": "pothole", "confidence": 0.9, "description": "A hole in a road."}
    )
    output = BytesIO()
    Image.new("RGB", (32, 32), "gray").save(output, format="PNG")
    state = fix_chat.start()
    fix_chat.handle_photo(state, output.getvalue())
    talk(state, "yes", "Main St 95670")
    while state.step != "review":
        talk(state, "Skip")
    assert state.messages[-1].block["has_photo"] is True
    assert rows(state)["Description"] == "A hole in a road."


def test_review_card_renders_escaped_on_the_page(cases_dir):
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    at.switch_page(routes.CITY_FIX).run()
    for text in ["pothole <b>here</b> by my house", "Main St 95670", "Skip", "Skip", "Skip"]:
        at.chat_input[0].set_value(text).run()
    at.chat_input[0].set_value("Skip").run()
    assert not at.exception, at.exception
    assert any("Please check your request" in m.value for m in at.markdown)
    bodies = " ".join(element.proto.body for element in at.get("html"))
    assert "&lt;b&gt;here&lt;/b&gt;" in bodies  # user text is escaped (NFR-SEC-05)
    assert "No photo" in bodies
    assert not cases_dir.exists()
