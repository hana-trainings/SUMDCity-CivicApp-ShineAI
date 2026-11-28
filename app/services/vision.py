"""Ask the model what a photo shows, choosing from OUR labels (CITY-003, NFR-CITY-01).

    from app.services import images, vision
    result = vision.classify_image(
        images.prepare(photo_bytes, name),
        labels=["pothole", "sidewalk", "graffiti", "illegal_dumping"],
        instructions="Which street problem is this? pothole: a hole in the road ...",
    )
    if result.unsure:
        ...  # ask the user to choose; never guess
    else:
        ...  # "This looks like a pothole. Is that right?"

Rules enforced here, in Python:
- Any label not in `labels` becomes "unknown".
- Confidence below 0.6 (or label "unknown") counts as unsure.
- If OpenAI is not set up or fails, the result is "unknown" with failed=True (no crash).

The call goes through llm.chat_json (the one OpenAI wrapper, NFR-LLM-01), so tests mock it
with the `fake_llm` fixture. Pass bytes from images.prepare(), never the raw upload.
"""

import base64
from typing import Any

from pydantic import BaseModel

from app.services import llm

UNKNOWN = "unknown"
UNSURE_BELOW = 0.6  # doc 04 section 3.2

SYSTEM_PROMPT = """You look at one photo for a friendly City of Rancho Cordova helper app.
{instructions}

Choose exactly ONE label from this list: {labels}.
If none of them fits, or you can't tell, use "unknown".
Describe only what you can see, in 1 to 3 short, plain sentences suitable for all ages.
Never describe people, faces or license plates, and never read out names or numbers on them.

Reply with JSON only:
{{"label": "one label from the list or unknown", "confidence": 0.0 to 1.0,
"description": "what is visible"}}"""


class VisionResult(BaseModel):
    label: str  # one of the given labels, or "unknown"
    confidence: float = 0.0  # 0.0 to 1.0, as reported by the model
    description: str = ""  # 1 to 3 sentences about what is visible
    failed: bool = False  # True when OpenAI could not be reached or set up

    @property
    def unsure(self) -> bool:
        """True when the app should ask the user to choose instead of trusting the label."""
        return self.label == UNKNOWN or self.confidence < UNSURE_BELOW


def _data_url(image_bytes: bytes) -> str:
    """The photo as a base64 data URL, the way the chat API accepts images inline."""
    return "data:image/jpeg;base64," + base64.b64encode(image_bytes).decode("ascii")


def _match_label(raw: Any, labels: list[str]) -> str:
    """The model's label if it is one of ours (case-insensitive), else "unknown"."""
    by_lower = {label.lower(): label for label in labels}
    return by_lower.get(str(raw or "").strip().lower(), UNKNOWN)


def _confidence(raw: Any) -> float:
    """A number between 0 and 1; anything unusable counts as 0 (unsure)."""
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return 0.0
    return min(max(value, 0.0), 1.0)


def classify_image(image_bytes: bytes, labels: list[str], instructions: str) -> VisionResult:
    """One OpenAI call that picks a label for the photo. Never raises for API problems."""
    system_prompt = SYSTEM_PROMPT.format(
        instructions=instructions, labels=", ".join(f'"{label}"' for label in labels)
    )
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": "Here is the photo."},
                {"type": "image_url", "image_url": {"url": _data_url(image_bytes)}},
            ],
        }
    ]
    try:
        data = llm.chat_json(system_prompt, messages, temperature=0)
    except llm.LLMError:
        return VisionResult(label=UNKNOWN, failed=True)
    return VisionResult(
        label=_match_label(data.get("label"), labels),
        confidence=_confidence(data.get("confidence")),
        description=str(data.get("description") or "").strip(),
    )
