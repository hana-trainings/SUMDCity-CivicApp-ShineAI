"""RanchoFix location and details tests (CITY-104). Offline; moderation is mocked."""

import pytest

from app.models.chat import ChatState
from app.services import moderation
from app.services.city import city_area, fix_chat


def talk(state: ChatState, *messages: str) -> ChatState:
    for text in messages:
        state.add_user(text)
        fix_chat.respond(state, text)
    return state


def at_location() -> ChatState:
    """A chat that has a category and description and now asks where it is."""
    state = talk(fix_chat.start(), "There is a big pothole on my street")
    assert state.step == "location"
    assert "An address or the nearest cross streets, plus the ZIP" in state.messages[-1].content
    return state


def asked_texts(state: ChatState) -> list[str]:
    return [m.content for m in state.messages if m.role == "assistant"]


def test_one_line_answer_fills_place_and_zip():
    state = talk(at_location(), "Folsom Blvd and Sunrise Blvd, Rancho Cordova 95670")
    assert state.fields["location"] == "Folsom Blvd and Sunrise Blvd, Rancho Cordova 95670"
    assert state.fields["zip_code"] == "95670"
    assert state.fields["area_status"] == "inside"
    assert state.step == "detail:size"  # the first pothole question from the data file
    labels = [c.label for c in state.messages[-1].choices]
    assert labels == ["Smaller than a plate", "About a tire", "Bigger than a tire", "Skip"]


def test_place_without_zip_asks_only_for_the_zip():
    state = talk(at_location(), "2729 Prospect Park Drive")
    assert state.step == "zip"
    talk(state, "95670")
    assert state.fields["location"] == "2729 Prospect Park Drive"
    assert state.fields["zip_code"] == "95670"


def test_zip_without_place_asks_only_for_the_place():
    state = talk(at_location(), "95742")
    assert state.step == "street"
    talk(state, "White Rock Rd and Sunrise Blvd")
    assert state.fields["location"] == "White Rock Rd and Sunrise Blvd"
    assert state.fields["zip_code"] == "95742"
    assert state.step == "detail:size"


def test_answer_with_no_place_and_no_zip_asks_again_softly():
    state = talk(at_location(), "um")
    assert state.step == "location"
    assert "5-digit ZIP" in state.messages[-1].content


def test_shared_zip_adds_a_note_and_continues():
    state = talk(at_location(), "Bradshaw Rd, 95827")
    assert state.fields["area_status"] == "maybe"
    assert state.fields["area_note"].startswith("Part of that ZIP is outside")
    assert city_area.check_address_url() in state.messages[-1].content
    assert state.step == "detail:size"


def test_zip_outside_the_city_stops_with_parcel_viewer_link():
    state = talk(at_location(), "915 I St, Sacramento 95814")
    last = state.messages[-1].content
    assert "isn't in Rancho Cordova" in last
    assert city_area.check_address_url() in last
    assert "location" not in state.fields and "zip_code" not in state.fields
    assert state.step == "location"  # no review, no submit


def test_details_chip_typed_and_skip_are_each_asked_once():
    state = talk(at_location(), "Main St 95670", "About a tire", "No")
    assert state.fields["details"] == {"size": "About a tire", "lane": "No"}  # "No" is real
    assert state.step == "name"
    state = talk(at_location(), "Main St 95670", "Skip", "skip")
    assert state.fields["details"] == {"size": "", "lane": ""}
    texts = asked_texts(state)
    assert sum("About how big is it?" in t for t in texts) == 1  # never asked twice
    assert sum("Is it in a traffic lane?" in t for t in texts) == 1


def test_category_without_questions_goes_straight_to_name():
    state = talk(fix_chat.start(), "other", "A broken bench in the park", "Main St 95670")
    assert state.step == "name"
    assert "so the City could follow up" in state.messages[-1].content
    assert [c.label for c in state.messages[-1].choices] == ["Skip"]


def test_name_and_contact_can_be_skipped():
    state = talk(at_location(), "Main St 95670", "Skip", "Skip", "Skip", "Skip")
    assert state.fields["name"] == "" and state.fields["contact"] == ""
    assert state.step == "review"


@pytest.mark.parametrize(
    ("typed", "saved"),
    [
        ("(916) 555-0100", "916-555-0100"),
        ("1-916-555-0100", "916-555-0100"),
        ("sam@example.com", "sam@example.com"),
    ],
)
def test_contact_accepts_a_phone_or_email(typed, saved):
    state = talk(at_location(), "Main St 95670", "Skip", "Skip", "Sam", typed)
    assert state.fields["name"] == "Sam"
    assert state.fields["contact"] == saved


def test_bad_contact_gets_a_soft_retry():
    state = talk(at_location(), "Main St 95670", "Skip", "Skip", "Skip", "call me maybe")
    assert "contact" not in state.fields
    assert "didn't catch a phone number or email" in state.messages[-1].content
    talk(state, "Skip")
    assert state.fields["contact"] == ""


def test_flagged_text_is_redirected_and_nothing_is_kept(fake_moderation):
    state = at_location()
    fake_moderation.flagged = True
    talk(state, "something rude, Main St 95670")
    assert moderation.flagged_message("street problems") in state.messages[-1].content
    assert "location" not in state.fields
    assert state.step == "location"


def test_chip_answers_and_contact_are_not_sent_to_moderation(fake_moderation):
    state = at_location()
    talk(state, "Main St 95670")
    sent = len(fake_moderation.calls)
    talk(state, "About a tire", "Skip", "Skip")  # chips: our own words
    assert len(fake_moderation.calls) == sent
    talk(state, "916-555-0100")  # contact step: pattern-checked, never sent anywhere
    assert len(fake_moderation.calls) == sent
    assert state.fields["contact"] == "916-555-0100"


def test_moderation_outage_lets_text_continue(fake_moderation):
    fake_moderation.error = RuntimeError("network down")
    state = talk(at_location(), "Main St 95670")
    assert state.fields["zip_code"] == "95670"


def test_progress_caption_counts_steps():
    state = at_location()
    assert state.data["progress"] == "Step 3 of ~8"  # pothole has two extra questions
