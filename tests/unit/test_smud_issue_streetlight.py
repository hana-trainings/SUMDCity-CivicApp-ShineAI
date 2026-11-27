"""Streetlight flow tests (SMUD-303, SMUD-305)."""

import json
import re

from app.models.chat import ChatState
from app.services.seed_data import load_json
from app.services.smud import issue_chat, streetlight_flow

HAPPY_PATH = (
    "Streetlight out",
    "Cobra cut-off",
    "123456",
    "Burned out, Broken glassware",
    "Folsom - 95630",
    "4512 Hedgerow Dr",
    "Iron Point and Blue Ravine",
    "public",
    "Street",
    "Jane Doe",
    "916-555-1234",
    "jane@example.com",
    "skip",
)


def talk(state: ChatState, *messages: str) -> ChatState:
    """Send messages the way chat_panel does: add the user message, then respond."""
    for text in messages:
        state.add_user(text)
        issue_chat.respond(state, text)
    return state


def assistant_texts(state: ChatState) -> list[str]:
    return [m.content for m in state.messages if m.role == "assistant"]


def test_happy_path_writes_valid_case(cases_dir):
    state = talk(issue_chat.start(), *HAPPY_PATH)
    assert state.step == "confirm"
    confirm = state.messages[-1]
    assert confirm.block["type"] == "confirm"
    assert [c.label for c in confirm.choices] == ["Submit report", "Change something"]
    labels = [row[0] for row in confirm.block["rows"]]
    assert "Pole number" in labels and "ud_number" not in labels

    talk(state, "submit")
    assert state.status == "complete"
    receipt = state.messages[-1].block
    assert receipt["type"] == "receipt"
    assert re.fullmatch(r"SMUD-\d{8}-[0-9A-F]{6}", receipt["data"]["case_id"])
    assert receipt["data"]["demo_note"] == "This demo did not send your report to SMUD."
    forms = load_json("smud/issue_forms.json")["forms"]
    assert receipt["data"]["official_form_url"] == forms["streetlight_out"]["official_url"]

    files = list(cases_dir.glob("case_*.json"))
    assert len(files) == 1
    record = json.loads(files[0].read_text(encoding="utf-8"))
    schema = load_json("smud/dark_streetlight_schema.json")
    report = record["report"]
    assert record["case_id"] == receipt["data"]["case_id"]
    assert record["sent_to_smud"] is False
    assert report["light_type"] in schema["lightTypes"]
    assert report["problem_types"] == ["Burned out", "Broken glassware"]
    assert report["city_zip"] in schema["cityZips"]
    assert report["street_suffix"] in schema["streetSuffixes"]
    assert report["property_location"] in schema["publicPropertyLocations"]
    assert report["phone_number"] == "9165551234"
    assert not state.data.get("progress")


def test_progress_caption_shows_step():
    state = talk(issue_chat.start(), "Streetlight out")
    assert state.data["progress"] == "Step 1 of ~13"
    talk(state, "Cobra cut-off")
    assert state.data["progress"] == "Step 2 of ~13"


def test_enum_steps_offer_chips_and_problems_are_multi_select():
    state = talk(issue_chat.start(), "Streetlight out")
    schema = load_json("smud/dark_streetlight_schema.json")
    assert [c.label for c in state.messages[-1].choices] == schema["lightTypes"]
    talk(state, "cobra", "skip")
    assert state.step == "problem_types"
    assert state.messages[-1].multi_select is True


def test_city_chips_exclude_roseville():
    state = talk(issue_chat.start(), "Streetlight out", "Hat", "skip", "Burned out")
    assert state.step == "city_zip"
    labels = [c.label for c in state.messages[-1].choices]
    assert labels and not any("Roseville" in label for label in labels)
    assert "Folsom - 95762" not in labels
    assert "Sacramento - 95814" in labels


def test_dont_know_pole_number_is_skip_and_not_reasked():
    state = talk(issue_chat.start(), "Streetlight out", "Hat", "I don't know the pole number")
    assert state.fields["ud_number"] == "unknown"
    assert state.step == "problem_types"
    assert sum("pole number" in text.lower() for text in assistant_texts(state)) == 1


def test_phone_decline_stores_placeholder_and_moves_on():
    state = talk(issue_chat.start(), *HAPPY_PATH[:10], "Skip")
    assert state.fields["phone_number"] == "0000000000"
    assert state.step == "email"
    talk(state, "no thanks")
    assert state.step == "additional_comments"


def test_one_line_address_fills_city_and_address():
    state = talk(
        issue_chat.start(), "Streetlight out", "Hat", "skip", "Burned out",
        "4512 Hedgerow Dr, Folsom, CA 95630",
    )
    assert state.fields["city_zip"] == "Folsom - 95630"
    assert state.fields["address"]["street_suffix"] == "Drive"
    assert state.step == "cross_streets"  # the address question was not asked again


def test_address_in_first_message_is_kept():
    state = talk(issue_chat.start(), "Streetlight out at 4512 Hedgerow Dr, Folsom, CA 95630")
    assert state.step == "light_type"
    assert state.fields["city_zip"] == "Folsom - 95630"
    talk(state, "Hat", "skip", "Burned out")
    assert state.step == "cross_streets"


def test_out_of_territory_city_is_soft_refusal(cases_dir):
    state = talk(
        issue_chat.start(), "Streetlight out", "Hat", "skip", "Burned out", "Roseville - 95661"
    )
    assert state.step == "city_zip"
    assert "service area" in state.messages[-1].content
    assert "city_zip" not in state.fields
    assert not cases_dir.exists()


def test_out_of_territory_address_is_refused(cases_dir):
    state = talk(
        issue_chat.start(), "Streetlight out", "Hat", "skip", "Burned out",
        "Sacramento - 95814", "100 Main St, Roseville, CA 95678",
    )
    assert state.step == "address"
    assert "service area" in state.messages[-1].content
    assert not cases_dir.exists()


def test_submit_needs_explicit_confirmation(cases_dir):
    state = talk(issue_chat.start(), *HAPPY_PATH, "hmm")
    assert state.step == "confirm"
    assert state.status == "collecting"
    assert not cases_dir.exists()


def test_change_something_reasks_only_that_step(cases_dir):
    state = talk(
        issue_chat.start(), *HAPPY_PATH, "change", "phone_number", "916-555-9999"
    )
    assert state.step == "confirm"
    assert state.fields["phone_number"] == "9165559999"
    keyed = [m for m in state.messages if m.block and m.block["type"] == "confirm"]
    assert len(keyed) == 1  # only the newest card uses the styled widget key
    talk(state, "yes")
    assert state.status == "complete"
    assert len(list(cases_dir.glob("case_*.json"))) == 1


def test_matching_helpers():
    assert streetlight_flow.match_light_type("it's a cobra") == "Cobra cut-off"
    assert streetlight_flow.match_light_type("that one") is None  # "that" is not "Hat"
    assert streetlight_flow.match_problem_types("Turns on and off repeatedly") == [
        "Turns on and off repeatedly"
    ]
    assert streetlight_flow.match_problem_types("it flickers and the glass is broken") == [
        "Turns on and off repeatedly",
        "Broken glassware",
    ]
    assert streetlight_flow.parse_address("5005 windplay ave")["street_suffix"] == "Avenue"
    assert streetlight_flow.parse_address("123 Broadway")["street_suffix"] == "None"
    city, message = streetlight_flow.match_city_zip("Elk Grove")
    assert city is None and "ZIP" in message
    assert streetlight_flow.match_city_zip("elk grove 95757")[0] == "Elk Grove - 95757"
