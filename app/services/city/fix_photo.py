"""Read a RanchoFix photo: prep, content check, category and description (CITY-102).

    reading = fix_photo.read_photo(photo_bytes)
    reading.outcome   # "refused" | "emergency" | "confident" | "unsure"

Order (doc 04 section 4.1, NFR-MOD-01, NFR-CITY-05):
1. images.prepare()        removes metadata, checks size and type
2. moderation (image)      before any other AI call; flagged or unavailable -> refused
3. vision.classify_image() labels = category ids, instructions from each `ai_hint`
4. safety gate             on the AI description, before anything is shown or kept

The photo is never saved; the prepared JPEG stays in memory for the review thumbnail.
The department is NOT read from the AI: the chat looks it up in fix_categories.json.
"""

from dataclasses import dataclass
from typing import Literal

from app.models.city_fix import FixEmergency
from app.services import images, moderation, vision
from app.services.city import fix_categories, fix_safety

TOPIC = "street problems"
OTHER_ID = "other"
MAX_DESCRIPTION = 400  # characters; the model is asked for 1 to 3 sentences

Outcome = Literal["refused", "emergency", "confident", "unsure"]

FAILED_MESSAGE = "I couldn't look at the photo right now."
UNKNOWN_MESSAGE = "I couldn't tell which street problem this photo shows."


@dataclass
class PhotoReading:
    outcome: Outcome
    message: str = ""  # friendly text for "refused" and "unsure"
    jpeg: bytes | None = None  # prepared photo, kept in memory only
    category_id: str | None = None  # set when "confident"
    description: str = ""  # what the AI saw (already passed the safety gate)
    emergency: FixEmergency | None = None


def _refused(result: moderation.ModerationResult) -> PhotoReading:
    if result.reason == "flagged":
        return PhotoReading("refused", moderation.flagged_message(TOPIC))
    return PhotoReading("refused", result.message or moderation.PHOTO_UNAVAILABLE_MESSAGE)


def _clean(description: str) -> str:
    text = " ".join(description.split())
    return text[:MAX_DESCRIPTION].rstrip()


def read_photo(raw: bytes) -> PhotoReading:
    """Run the four steps above. Never raises for a bad photo or an API problem."""
    try:
        jpeg = images.prepare(raw)
    except images.ImageError as error:
        return PhotoReading("refused", str(error))

    checked = moderation.check_content(image=jpeg)
    if not checked.allowed:
        return _refused(checked)

    result = vision.classify_image(
        jpeg, fix_categories.category_ids(), fix_categories.vision_instructions()
    )
    if result.failed:
        return PhotoReading("unsure", FAILED_MESSAGE, jpeg=jpeg)

    description = _clean(result.description)
    # Safety first: check what the model saw, even when the label is "unknown".
    emergency = fix_safety.check_emergency(description)
    if emergency:
        return PhotoReading("emergency", jpeg=jpeg, emergency=emergency)
    # Keep the description only for street problems: for "unknown" (a pet, a selfie)
    # we don't repeat what the model saw.
    if result.label == vision.UNKNOWN:
        description = ""
    # "other" means "a street problem that isn't on the list": the user picks, we never guess.
    if result.unsure or result.label == OTHER_ID:
        return PhotoReading("unsure", UNKNOWN_MESSAGE, jpeg=jpeg, description=description)
    return PhotoReading("confident", jpeg=jpeg, category_id=result.label, description=description)
