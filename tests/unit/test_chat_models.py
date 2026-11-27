"""Tests for app/models/chat.py (CORE-06 data shapes)."""

from app.models.chat import ChatState, chips


def test_add_messages_and_history():
    state = ChatState()
    state.add_assistant("Hi! What can I help with?", chips("Yes", "No"))
    state.add_user("Yes")
    assert state.last_assistant().choices[0].value == "Yes"
    assert state.history_for_llm() == [
        {"role": "assistant", "content": "Hi! What can I help with?"},
        {"role": "user", "content": "Yes"},
    ]


def test_defaults():
    state = ChatState()
    assert state.status == "collecting"
    assert state.fields == {} and state.messages == []
