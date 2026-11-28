"""RanchoGreen photo and unknown-item step (CITY-202). OpenAI is always mocked."""

from io import BytesIO

import pytest
from PIL import Image

from app.services import moderation
from app.services.city import green_ai, green_chat, waste


def chat(*messages: str, state=None):
    state = state or green_chat.start()
    for text in messages:
        state.add_user(text)
        green_chat.respond(state, text)
    return state


def last(state):
    return state.messages[-1]


def labels(message):
    return [choice.label for choice in message.choices]


def photo_bytes(color=(200, 120, 40)) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (64, 48), color).save(buffer, format="PNG")
    return buffer.getvalue()


BIN_LABELS = [waste.bin_label(bin_id) for bin_id in waste.bin_ids()]


@pytest.fixture
def ai(fake_llm, fake_moderation):
    """OpenAI 'configured': moderation passes, chat replies are queued per test."""
    return fake_llm


# ---------- typed items that are not in the data ----------


def test_unknown_item_without_a_key_offers_the_five_bins_and_not_sure():
    state = chat("rubber duck")
    assert labels(last(state)) == [*BIN_LABELS, "I'm not sure"]
    assert last(state).content.endswith("Which one do you think?")


def test_unknown_item_runs_the_content_check_then_one_ai_call(ai, fake_moderation):
    ai.replies.append({"bin": "garbage", "item": "Rubber Duck", "confidence": 0.9})
    state = chat("a squeaky rubber duck")
    assert fake_moderation.calls[0] == [{"type": "text", "text": "a squeaky rubber duck"}]
    assert len(ai.calls) == 1
    assert "rubber duck" in last(state).content
    assert "Trash cart" in last(state).content
    assert labels(last(state)) == ["Yes", "No", "That's not right"]


def test_ai_prompt_lists_the_bins_from_the_data(ai):
    ai.replies.append({"bin": "garbage", "item": "rubber duck", "confidence": 0.9})
    chat("rubber duck")
    system = ai.calls[0][0]["content"]
    for bin_id in waste.bin_ids():
        assert f"- {bin_id}: {waste.bin_label(bin_id)}" in system


@pytest.mark.parametrize(
    "reply",
    [
        {"bin": "compost pile", "item": "rubber duck", "confidence": 0.9},  # not our bin
        {"bin": "unknown", "item": "rubber duck", "confidence": 0.9},
        {"bin": "garbage", "item": "rubber duck", "confidence": 0.3},  # unsure
        RuntimeError("network down"),
    ],
)
def test_invalid_or_unsure_ai_answers_ask_the_user(ai, reply):
    ai.replies.append(reply)
    state = chat("rubber duck")
    assert labels(last(state)) == [*BIN_LABELS, "I'm not sure"]


def test_data_bin_wins_over_the_ai_bin(ai):
    ai.replies.append({"bin": "recycling", "item": "pizza box", "confidence": 0.95})
    state = chat("an old pizza carton")
    assert "Organics (green cart)" in last(state).content
    assert "Recycling (blue cart)" not in last(state).content


def test_ai_item_that_is_a_safety_item_shows_the_note_first(ai):
    ai.replies.append({"bin": "garbage", "item": "battery", "confidence": 0.9})
    state = chat("the thing from my remote control")
    safety, answer = state.messages[-2:]
    assert waste.NOT_IN_CART in safety.content
    assert waste.bin_label("hazardous") in answer.content


def test_ai_hazardous_bin_for_an_unlisted_item_shows_the_note_first(ai):
    ai.replies.append({"bin": "hazardous", "item": "nail polish", "confidence": 0.9})
    state = chat("nail polish")
    assert waste.NOT_IN_CART in state.messages[-2].content


def test_flagged_text_gets_the_polite_redirect_and_no_ai_call(ai, fake_moderation):
    fake_moderation.flagged = True
    state = chat("something not ok")
    assert last(state).content == moderation.flagged_message("recycling and trash")
    assert ai.calls == []


def test_known_items_skip_the_content_check(ai, fake_moderation):
    chat("pizza box")
    assert fake_moderation.calls == []
    assert ai.calls == []


# ---------- choosing a bin ----------


def test_choosing_a_bin_shows_its_rules_from_the_data():
    state = chat("rubber duck", "garbage")
    assert "Trash cart" in last(state).content
    assert last(state).block["rules"] == waste.bin_info("garbage")["rules"]


def test_typed_bin_label_also_works():
    state = chat("rubber duck", "Recycling (blue cart)")
    assert last(state).block["rules"] == waste.bin_info("recycling")["rules"]


def test_not_sure_shows_the_bin_guide_with_all_five_bins():
    state = chat("rubber duck", "I'm not sure")
    block = last(state).block
    assert block["type"] == "green_bin_guide"
    assert [entry["label"] for entry in block["bins"]] == BIN_LABELS
    assert labels(last(state)) == BIN_LABELS


def test_thats_not_right_lets_the_user_correct_the_ai(ai):
    ai.replies.append({"bin": "garbage", "item": "rubber duck", "confidence": 0.9})
    state = chat("rubber duck", "That's not right")
    assert "**rubber duck**" in last(state).content
    assert labels(last(state)) == [*BIN_LABELS, "I'm not sure"]


def test_a_new_item_while_choosing_a_bin_is_answered_as_an_item():
    state = chat("rubber duck", "milk jug")
    assert "Recycling (blue cart)" in last(state).content


# ---------- photos ----------


def test_photo_without_a_key_shows_the_setup_message():
    state = green_chat.start()
    green_chat.handle_photo(state, photo_bytes())
    assert state.messages[-2].content == green_chat.PHOTO_USER_TEXT
    assert last(state).content == moderation.PHOTO_SETUP_MESSAGE


def test_unreadable_photo_gets_a_friendly_message():
    state = green_chat.start()
    green_chat.handle_photo(state, b"not an image")
    assert "JPG or PNG" in last(state).content


def test_flagged_photo_gets_the_polite_redirect_and_no_vision_call(ai, fake_moderation):
    fake_moderation.flagged = True
    state = green_chat.start()
    green_chat.handle_photo(state, photo_bytes())
    assert last(state).content == moderation.flagged_message("recycling and trash")
    assert ai.calls == []


def test_photo_uses_the_five_bin_ids_and_the_data_wins(ai):
    ai.replies.append(
        {"label": "garbage", "confidence": 0.9, "description": "Banana peel: a yellow peel."}
    )
    state = green_chat.start()
    green_chat.handle_photo(state, photo_bytes())
    system = ai.calls[0][0]["content"]
    for bin_id in waste.bin_ids():
        assert f'"{bin_id}"' in system
    assert "This looks like **banana peel**" in last(state).content
    assert "Organics (green cart)" in last(state).content
    assert labels(last(state)) == ["Yes", "No", "That's not right"]


def test_photo_of_an_unlisted_item_uses_the_ai_bin(ai):
    ai.replies.append(
        {"label": "ewaste", "confidence": 0.8, "description": "cordless drill: a power tool"}
    )
    state = green_chat.start()
    green_chat.handle_photo(state, photo_bytes())
    assert "cordless drill" in last(state).content
    assert "Electronic waste" in last(state).content


@pytest.mark.parametrize(
    "reply",
    [
        {"label": "unknown", "confidence": 0.9, "description": "something blurry"},
        {"label": "spaceship", "confidence": 0.9, "description": "toy: a toy"},
        {"label": "garbage", "confidence": 0.2, "description": "toy: a toy"},
        RuntimeError("vision down"),
    ],
)
def test_unsure_photo_offers_the_bins(ai, reply):
    ai.replies.append(reply)
    state = green_chat.start()
    green_chat.handle_photo(state, photo_bytes())
    assert labels(last(state)) == [*BIN_LABELS, "I'm not sure"]


def test_the_same_photo_is_handled_only_once(ai):
    ai.replies.append({"label": "organics", "confidence": 0.9, "description": "leaves: leaves"})
    state = green_chat.start()
    photo = photo_bytes()
    green_chat.handle_photo(state, photo)
    count = len(state.messages)
    green_chat.handle_photo(state, photo)  # Streamlit reruns the page on every click
    assert len(state.messages) == count
    assert len(ai.calls) == 1


# ---------- validation helpers ----------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Pizza Box!!", "pizza box"),
        ("a very long name for one simple little item", "a very long name for"),
        ("<b>jar</b>", "b jar b"),  # no HTML or markdown characters survive
        (None, ""),
    ],
)
def test_clean_item_name(raw, expected):
    assert green_ai.clean_item_name(raw) == expected


def test_valid_bin_only_accepts_our_five_bins():
    assert green_ai.valid_bin("Recycling") == "recycling"
    assert green_ai.valid_bin("blue bin") == "unknown"
