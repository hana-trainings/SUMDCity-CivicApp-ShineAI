"""Tests for the content check (CITY-004). OpenAI is mocked with fake_moderation."""

from app.services import llm, moderation

PHOTO = b"\xff\xd8\xff fake jpeg bytes"


def test_allowed_text(fake_moderation):
    result = moderation.check_content(text="There is a pothole on my street")
    assert (result.allowed, result.reason, result.ai_ok) == (True, "ok", True)
    assert fake_moderation.calls == [[{"type": "text", "text": "There is a pothole on my street"}]]
    assert moderation.is_allowed(text="pothole")


def test_allowed_photo_is_sent_as_data_url(fake_moderation):
    assert moderation.is_allowed(image=PHOTO)
    part = fake_moderation.calls[0][0]
    assert part["type"] == "image_url"
    assert part["image_url"]["url"].startswith("data:image/jpeg;base64,")


def test_text_and_photo_are_checked_together(fake_moderation):
    moderation.check_content(text="what bin?", image=PHOTO)
    assert [part["type"] for part in fake_moderation.calls[0]] == ["text", "image_url"]


def test_flagged_text_and_photo_are_refused(fake_moderation):
    fake_moderation.flagged = True
    for result in (
        moderation.check_content(text="something not ok"),
        moderation.check_content(image=PHOTO),
    ):
        assert (result.allowed, result.reason, result.ai_ok) == (False, "flagged", False)
    assert not moderation.is_allowed(text="something not ok")


def test_flagged_message_names_the_tool_topic():
    assert moderation.flagged_message("recycling") == (
        "I can only help with recycling. Please try a different photo or question."
    )


def test_api_failure_refuses_photos(fake_moderation):
    fake_moderation.error = RuntimeError("network down")
    result = moderation.check_content(image=PHOTO)
    assert (result.allowed, result.reason) == (False, "unavailable")
    assert result.message == moderation.PHOTO_UNAVAILABLE_MESSAGE
    assert not moderation.is_allowed(text="hi", image=PHOTO)


def test_api_failure_lets_text_continue_rule_based_only(fake_moderation):
    fake_moderation.error = RuntimeError("network down")
    result = moderation.check_content(text="pothole on Folsom Blvd")
    assert (result.allowed, result.reason) == (True, "unavailable")
    assert result.ai_ok is False  # no other AI call after a failed check
    assert moderation.is_allowed(text="pothole on Folsom Blvd")


def test_no_api_key_refuses_photos_and_allows_text():
    assert not llm.is_configured()
    photo = moderation.check_content(image=PHOTO)
    assert (photo.allowed, photo.reason) == (False, "not_configured")
    assert "OPENAI_API_KEY" in photo.message
    text = moderation.check_content(text="pothole")
    assert (text.allowed, text.reason, text.ai_ok) == (True, "not_configured", False)


def test_nothing_to_check_is_allowed_without_a_call(fake_moderation):
    assert moderation.check_content(text="   ").reason == "empty"
    assert moderation.is_allowed()
    assert fake_moderation.calls == []


def test_moderation_is_blocked_offline_even_with_a_key(fake_llm):
    # conftest blocks the real endpoint; a failed check refuses the photo, no network.
    assert llm.is_configured()
    assert moderation.check_content(image=PHOTO).reason == "unavailable"


# Saved at import time, before the autouse fixture swaps it for the offline blocker.
REAL_CREATE_MODERATION = llm._create_moderation


class _FakeClient:
    """Stands in for openai.OpenAI so the real request code runs without a network."""

    sent: dict = {}

    def __init__(self, **kwargs) -> None:
        self.moderations = self

    def create(self, **kwargs):
        _FakeClient.sent = kwargs
        results = [type("R", (), {"flagged": False})(), type("R", (), {"flagged": True})()]
        return type("Response", (), {"results": results})()


def test_create_moderation_uses_omni_model_and_any_flag(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    monkeypatch.setattr(llm, "OpenAI", _FakeClient)
    inputs = [{"type": "text", "text": "hello"}]
    assert REAL_CREATE_MODERATION(inputs) is True
    assert _FakeClient.sent == {"model": "omni-moderation-latest", "input": inputs}
