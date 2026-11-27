"""Tests for app/services/llm.py (CORE-05). No network: the fake_llm fixture answers."""

import pytest

from app.services import llm


def test_not_configured_without_key():
    assert llm.is_configured() is False
    with pytest.raises(llm.LLMError):
        llm.chat_json("system", [{"role": "user", "content": "hi"}])


def test_chat_turn_parses_structured_reply(fake_llm):
    fake_llm.replies.append(
        {
            "reply": "Thanks!",
            "extracted_fields": {"zip_code": "95814", "kwh": None},
            "ready_for_report": True,
        }
    )
    turn = llm.chat_turn("Be nice.", [{"role": "user", "content": "95814"}], {"bill": 100})
    assert turn.reply == "Thanks!"
    assert turn.extracted_fields == {"zip_code": "95814"}  # empty values dropped
    assert turn.ready_for_report is True
    system_message = fake_llm.calls[0][0]["content"]
    assert '"bill": 100' in system_message


def test_json_wrapped_in_words_is_recovered(fake_llm):
    fake_llm.replies.append('Sure! {"reply": "ok"} hope that helps')
    assert llm.chat_json("s", [])["reply"] == "ok"


def test_bad_json_raises(fake_llm):
    fake_llm.replies.append("no json here")
    with pytest.raises(llm.LLMError):
        llm.chat_json("s", [])


def test_api_errors_become_llm_error(fake_llm):
    fake_llm.replies.append(RuntimeError("network down"))
    with pytest.raises(llm.LLMError):
        llm.complete_text("s", "u")


def test_complete_text(fake_llm):
    fake_llm.replies.append("  Plain answer.  ")
    assert llm.complete_text("s", "u") == "Plain answer."
