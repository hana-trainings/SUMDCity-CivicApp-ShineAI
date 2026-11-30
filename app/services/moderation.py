"""Content check for City photos and messages (CITY-004, doc 04 section 3.2, NFR-MOD-01).

Run it on every City photo and typed City message BEFORE any other AI call:

    result = moderation.check_content(text=user_text, image=prepared_jpeg)
    if not result.allowed:
        reply(result.message or moderation.flagged_message("street problems"))
        return  # save nothing
    if not result.ai_ok:
        ...  # text only: continue with rule-based steps, no other AI call
    ...      # safe to call the chat or vision helpers

Or, when a yes/no is enough:  moderation.is_allowed(text=user_text)

Rules:
- Flagged by OpenAI          -> not allowed (reason "flagged").
- The check fails (network)  -> photos refused, text allowed (reason "unavailable").
- No OpenAI key set up       -> photos refused, text allowed (reason "not_configured").
- Nothing to check           -> allowed.
"""

from dataclasses import dataclass
from typing import Any, Literal

from app.services import llm
from app.services.images import to_data_url

Reason = Literal["ok", "flagged", "unavailable", "not_configured", "empty"]

# AC2: the caller fills in its own topic, e.g. "street problems" or "recycling".
FLAGGED_MESSAGE = "I can only help with {topic}. Please try a different photo or question."
PHOTO_UNAVAILABLE_MESSAGE = "Photo check is unavailable right now, please describe it in words."
PHOTO_SETUP_MESSAGE = (
    "Photos need the assistant to be set up (OPENAI_API_KEY), please describe it in words."
)


@dataclass(frozen=True)
class ModerationResult:
    allowed: bool  # False: show a message and save nothing
    reason: Reason
    message: str = ""  # for refused photos; flagged content uses flagged_message(topic)

    @property
    def ai_ok(self) -> bool:
        """True only when the content was checked and passed, so other AI calls may run.

        When the check could not run, text is still allowed but must stay on rule-based steps.
        """
        return self.reason in ("ok", "empty")


def flagged_message(topic: str) -> str:
    """The polite redirect for flagged content (doc 04 CITY-004 AC2)."""
    return FLAGGED_MESSAGE.format(topic=topic)


def _inputs(text: str | None, image: bytes | None) -> list[dict[str, Any]]:
    """Text and image parts for the moderation endpoint."""
    parts: list[dict[str, Any]] = []
    if text and text.strip():
        parts.append({"type": "text", "text": text})
    if image:
        parts.append({"type": "image_url", "image_url": {"url": to_data_url(image)}})
    return parts


def _check_failed(image: bytes | None, reason: Reason, photo_message: str) -> ModerationResult:
    """No answer from OpenAI: refuse photos (we can't see them), let text continue."""
    if image:
        return ModerationResult(allowed=False, reason=reason, message=photo_message)
    return ModerationResult(allowed=True, reason=reason)


def check_content(text: str | None = None, image: bytes | None = None) -> ModerationResult:
    """Check a typed message and/or a prepared photo (bytes from images.prepare())."""
    inputs = _inputs(text, image)
    if not inputs:
        return ModerationResult(allowed=True, reason="empty")
    if not llm.is_configured():
        return _check_failed(image, "not_configured", PHOTO_SETUP_MESSAGE)
    try:
        flagged = llm.is_flagged(inputs)
    except llm.LLMError:
        return _check_failed(image, "unavailable", PHOTO_UNAVAILABLE_MESSAGE)
    if flagged:
        return ModerationResult(allowed=False, reason="flagged")
    return ModerationResult(allowed=True, reason="ok")


def is_allowed(text: str | None = None, image: bytes | None = None) -> bool:
    """Yes/no version of check_content(), as named in doc 04 section 3.2."""
    return check_content(text=text, image=image).allowed
