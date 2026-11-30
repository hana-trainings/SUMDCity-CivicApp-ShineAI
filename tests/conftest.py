"""Shared test setup. Every unit test runs OFFLINE (NFR-TEST-01).

The autouse fixture below makes sure no test reads your real .env or secrets.toml,
so OpenAI looks "not configured" unless a test asks for `fake_llm`.

Fixtures you can use:
- session_state : a clean st.session_state
- fake_llm      : pretends OpenAI is configured and returns canned replies.
                  Queue replies with fake_llm.replies.append({...} or "text");
                  inspect what was sent with fake_llm.calls.
- fake_moderation : pretends OpenAI is configured and answers the content check.
                  Set fake_moderation.flagged = True, or .error = RuntimeError(...);
                  inspect what was sent with fake_moderation.calls.
- cases_dir     : a temp folder for demo case files (CASES_DIR points to it)
"""

import json
from typing import Any

import pytest
import streamlit as st

from app.config import settings
from app.services import llm


@pytest.fixture(autouse=True)
def offline_settings(monkeypatch):
    """Ignore real .env / secrets.toml; no OpenAI key unless a test sets one."""
    monkeypatch.setattr(settings, "load_dotenv", lambda *args, **kwargs: None)
    monkeypatch.setattr(settings.st.secrets, "load_if_toml_exists", lambda: False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    monkeypatch.delenv("CASES_DIR", raising=False)
    # A test that sets a key (fake_llm) must still never reach the moderation endpoint.
    monkeypatch.setattr(llm, "_create_moderation", _blocked_moderation)


def _blocked_moderation(inputs) -> bool:
    raise llm.LLMError("Moderation is blocked in tests; use the fake_moderation fixture")


@pytest.fixture
def session_state():
    """Give each test a clean st.session_state."""
    st.session_state.clear()
    yield st.session_state
    st.session_state.clear()


class FakeLLM:
    def __init__(self) -> None:
        self.replies: list[Any] = []  # dicts are returned as JSON text, strings as-is
        self.calls: list[list[dict[str, str]]] = []

    def __call__(self, messages, *, json_mode: bool, temperature: float) -> str:
        self.calls.append(messages)
        if not self.replies:
            raise llm.LLMError("FakeLLM has no reply queued")
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return json.dumps(reply) if isinstance(reply, dict) else str(reply)


@pytest.fixture
def fake_llm(monkeypatch) -> FakeLLM:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    fake = FakeLLM()
    monkeypatch.setattr(llm, "_create_completion", fake)
    return fake


@pytest.fixture
def cases_dir(tmp_path, monkeypatch):
    folder = tmp_path / "cases"
    monkeypatch.setenv("CASES_DIR", str(folder))
    return folder


class FakeModeration:
    def __init__(self) -> None:
        self.flagged = False
        self.error: Exception | None = None
        self.calls: list[list[dict[str, Any]]] = []

    def __call__(self, inputs) -> bool:
        self.calls.append(inputs)
        if self.error is not None:
            raise self.error
        return self.flagged


@pytest.fixture
def fake_moderation(monkeypatch) -> FakeModeration:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    fake = FakeModeration()
    monkeypatch.setattr(llm, "_create_moderation", fake)
    return fake
