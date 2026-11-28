"""RanchoFix photo to category tests (CITY-102). Vision and moderation are mocked.

fake_llm answers the vision call; fake_moderation answers the content check. No test sends
a real photo anywhere (NFR-CITY-06).
"""

from io import BytesIO

import pytest
from PIL import Image

from app.models.chat import ChatState
from app.services import moderation
from app.services.city import fix_categories, fix_chat


def make_photo(color: str = "gray") -> bytes:
    output = BytesIO()
    Image.new("RGB", (64, 48), color).save(output, format="PNG")
    return output.getvalue()


def vision_reply(label: str, confidence: float = 0.9, description: str = "A hole in a road."):
    return {"label": label, "confidence": confidence, "description": description}


def talk(state: ChatState, *messages: str) -> ChatState:
    for text in messages:
        state.add_user(text)
        fix_chat.respond(state, text)
    return state


def test_confident_photo_asks_to_confirm(fake_llm, fake_moderation):
    fake_llm.replies.append(vision_reply("pothole"))
    state = fix_chat.start()
    fix_chat.handle_photo(state, make_photo())
    last = state.messages[-1]
    assert "This looks like a **pothole**. Is that right?" in last.content
    assert "A hole in a road." in last.content  # says what it sees
    assert [c.label for c in last.choices] == ["Yes", "Choose another"]
    assert state.step == "confirm_category"
    assert fix_chat.photo_for_review(state) is not None  # kept in memory for the thumbnail


def test_yes_keeps_the_category_and_the_ai_description(fake_llm, fake_moderation):
    fake_llm.replies.append(vision_reply("pothole"))
    state = fix_chat.start()
    fix_chat.handle_photo(state, make_photo())
    talk(state, "yes")
    assert state.fields["category"] == "pothole"
    assert state.fields["description"] == "A hole in a road."


def test_choose_another_shows_the_category_chips(fake_llm, fake_moderation):
    fake_llm.replies.append(vision_reply("graffiti"))
    state = fix_chat.start()
    fix_chat.handle_photo(state, make_photo())
    talk(state, "choose")
    assert "category" not in state.fields
    assert len(state.messages[-1].choices) == len(fix_categories.load_categories())
    talk(state, "sidewalk")
    assert state.fields["category"] == "sidewalk"


@pytest.mark.parametrize(
    "reply",
    [
        vision_reply("pothole", confidence=0.3),  # unsure
        vision_reply("cat", description="A cat on a sofa."),  # not a street problem
        vision_reply("unknown", description="A plate of food."),
        vision_reply("other"),  # a street problem not on the list: the user picks
    ],
)
def test_unsure_or_unknown_photo_asks_the_user_to_choose(fake_llm, fake_moderation, reply):
    fake_llm.replies.append(reply)
    state = fix_chat.start()
    fix_chat.handle_photo(state, make_photo())
    last = state.messages[-1]
    assert "Which of these is closest" in last.content
    assert len(last.choices) == len(fix_categories.load_categories())
    assert "category" not in state.fields  # never guesses
    assert "cat" not in state.fields.get("description", "").lower()
    assert "food" not in state.fields.get("description", "").lower()


def test_vision_failure_falls_back_to_chips(fake_llm, fake_moderation):
    state = fix_chat.start()  # no reply queued: the fake raises LLMError
    fix_chat.handle_photo(state, make_photo())
    assert "couldn't look at the photo" in state.messages[-1].content
    assert state.messages[-1].choices


def test_flagged_photo_is_refused_before_vision(fake_llm, fake_moderation):
    fake_moderation.flagged = True
    state = fix_chat.start()
    fix_chat.handle_photo(state, make_photo())
    assert moderation.flagged_message("street problems") in state.messages[-1].content
    assert fake_llm.calls == []  # moderation runs before any other AI call
    assert fix_chat.photo_for_review(state) is None


def test_photo_without_api_key_asks_for_words():
    state = fix_chat.start()
    fix_chat.handle_photo(state, make_photo())
    assert moderation.PHOTO_SETUP_MESSAGE in state.messages[-1].content


def test_unreadable_photo_gets_a_friendly_message():
    state = fix_chat.start()
    fix_chat.handle_photo(state, b"not an image")
    assert "JPG or PNG" in state.messages[-1].content


def test_ai_description_goes_through_the_safety_gate(fake_llm, fake_moderation, cases_dir):
    fake_llm.replies.append(vision_reply("pothole", description="Smoke rises from a car crash."))
    state = fix_chat.start()
    fix_chat.handle_photo(state, make_photo())
    assert state.status == "emergency"
    assert state.messages[-1].block["type"] == "emergency"
    assert not cases_dir.exists()


def test_same_photo_is_read_once(fake_llm, fake_moderation):
    fake_llm.replies.append(vision_reply("pothole"))
    state = fix_chat.start()
    photo = make_photo()
    fix_chat.handle_photo(state, photo)
    count = len(state.messages)
    assert not fix_chat.is_new_photo(state, photo)
    fix_chat.handle_photo(state, photo)  # a rerun: nothing new happens
    assert len(state.messages) == count
    assert len(fake_llm.calls) == 1


def test_vision_prompt_uses_category_ids_hints_and_privacy_rules(fake_llm, fake_moderation):
    fake_llm.replies.append(vision_reply("pothole"))
    fix_chat.handle_photo(fix_chat.start(), make_photo())
    system = fake_llm.calls[0][0]["content"]
    for category in fix_categories.load_categories():
        assert f'"{category.id}"' in system
        assert category.ai_hint in system
    assert "Never describe people, faces or license plates" in system
    assert "1 to 3 plain sentences" in system
    assert '"unknown"' in system


def test_department_never_comes_from_the_ai(fake_llm, fake_moderation):
    reply = vision_reply("illegal_dumping", description="A couch on the sidewalk.")
    reply["department"] = "Some other office"
    fake_llm.replies.append(reply)
    state = fix_chat.start()
    fix_chat.handle_photo(state, make_photo())
    talk(state, "yes")
    assert "department" not in state.fields  # looked up from fix_categories.json instead
    category = fix_categories.get_category(state.fields["category"])
    assert category.department == "Code Enforcement (Neighborhood Services)"


# ---------- typed reports (rule-based category from keywords) ----------


def test_typed_report_detects_the_category_and_keeps_the_description():
    state = talk(fix_chat.start(), "There is a big pothole on my street")
    assert state.fields["category"] == "pothole"
    assert state.fields["description"] == "There is a big pothole on my street"


def test_keyword_must_be_a_whole_word():
    assert fix_categories.detect_categories("The stage was empty") == []
    assert [c.id for c in fix_categories.detect_categories("two potholes")] == ["pothole"]


def test_two_categories_ask_which_fits_best():
    state = talk(fix_chat.start(), "graffiti next to a pothole")
    assert state.messages[-1].content == "Which one fits best?"
    assert [c.value for c in state.messages[-1].choices] == ["pothole", "graffiti"]


def test_unknown_text_asks_with_chips_and_keeps_the_description():
    state = talk(fix_chat.start(), "A broken bench in the park")
    assert "Which of these is closest" in state.messages[-1].content
    talk(state, "other")
    assert state.fields["category"] == "other"
    assert state.fields["description"] == "A broken bench in the park"


def test_chip_only_asks_for_a_description():
    state = talk(fix_chat.start(), "pothole")
    assert state.step == "description"
    talk(state, "Deep hole by the bus stop")
    assert state.fields["description"] == "Deep hole by the bus stop"


def test_unknown_photo_description_is_still_safety_checked(fake_llm, fake_moderation):
    fake_llm.replies.append(vision_reply("unknown", description="A tree fell on the road."))
    state = fix_chat.start()
    fix_chat.handle_photo(state, make_photo())
    assert state.status == "emergency"
