"""CITY-304: AI fallback picks a project id from the data; Python validates it."""

from app.services import llm
from app.services.city import permit_chat, permits


def test_valid_id_is_used(fake_llm):
    fake_llm.replies.append({"project_id": "adu"})
    assert permits.ai_pick_project("a little house for grandma out back") == "adu"
    prompt = fake_llm.calls[0][0]["content"]
    assert "- adu:" in prompt and "- patio_cover:" in prompt  # ids come from the data


def test_invented_id_counts_as_unknown(fake_llm):
    fake_llm.replies.append({"project_id": "treehouse"})
    assert permits.ai_pick_project("a tree house") is None


def test_error_counts_as_unknown(fake_llm):
    fake_llm.replies.append(llm.LLMError("down"))
    assert permits.ai_pick_project("a tree house") is None


def test_no_key_skips_the_ai():
    assert permits.ai_pick_project("a tree house") is None


def test_chat_confirms_before_answering(fake_llm, fake_moderation):
    fake_llm.replies.append({"project_id": "adu"})
    state = permit_chat.start()
    permit_chat.respond(state, "a little house for grandma out back")
    last = state.messages[-1]
    assert "It sounds like a **adu or jadu" in last.content
    assert [c.label for c in last.choices] == ["Yes", "Choose another"]
    permit_chat.respond(state, "Yes")
    assert state.messages[-1].block["type"] == "permit_answer"
    assert state.data["project_id"] == "adu"


def test_no_after_the_guess_shows_the_list(fake_llm, fake_moderation):
    fake_llm.replies.append({"project_id": "adu"})
    state = permit_chat.start()
    permit_chat.respond(state, "a little house for grandma out back")
    permit_chat.respond(state, "No")
    assert state.step == "choose_project"
    assert len(fake_llm.calls) == 1  # "No" never calls the AI again


def test_flagged_text_gets_a_polite_redirect(fake_llm, fake_moderation):
    fake_moderation.flagged = True
    state = permit_chat.start()
    permit_chat.respond(state, "something not okay")
    assert "I can only help with home project permits" in state.messages[-1].content
    assert fake_llm.calls == []
