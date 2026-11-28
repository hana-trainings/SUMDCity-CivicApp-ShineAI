"""The AI step of the Recycling helper (CITY-202, doc 04 section 5.2).

Used only when the item is NOT in waste_guide.json (a photo, or a typed name we don't know).
The AI picks one of the five bins and names the item in a few words. Python then checks:
- The bin must be one of our five bin ids; anything else becomes "unknown" (NFR-CITY-01).
- The item name is cleaned to a few plain words.
- The caller looks the item name up in the data: if it matches, the DATA's bin wins.

Callers run the content check (moderation) first; this module only talks to the model.
"""

import re
from typing import Any

from app.models.city_green import BinGuess
from app.services import llm, vision
from app.services.city import waste

UNKNOWN = "unknown"
MAX_ITEM_WORDS = 5
MAX_ITEM_CHARS = 40

TEXT_PROMPT = """You help people in Rancho Cordova, California sort household items.
These are the only bins, as "id: label - rules":
{bins}

The user names one item. Pick the ONE bin id where it belongs. If you can't tell, or the
message is not about an item to throw away, use "unknown".
Also give a short, plain name for the item (1 to 5 words), suitable for all ages.

Reply with JSON only:
{{"bin": "one bin id or unknown", "item": "short item name", "confidence": 0.0 to 1.0}}"""

PHOTO_INSTRUCTIONS = """Which bin does the main item in this photo belong in, in Rancho
Cordova, California? The labels are bin ids, as "id: label - rules":
{bins}
Start the description with a short name for the item (1 to 5 words), then a colon, for
example "pizza box: a cardboard box with grease spots." """


def bins_for_prompt() -> str:
    """One line per bin from the data, so the model sees our real rules."""
    lines = []
    for bin_id in waste.bin_ids():
        info = waste.bin_info(bin_id)
        lines.append(f"- {bin_id}: {waste.bin_label(bin_id)} - {info['rules']}")
    return "\n".join(lines)


def valid_bin(raw: Any) -> str:
    """The bin id if it is one of our five (case-insensitive), else "unknown"."""
    value = str(raw or "").strip().lower()
    return value if value in waste.bin_ids() else UNKNOWN


def clean_item_name(raw: Any) -> str:
    """A few plain words, lower case. The AI's text is untrusted, so we keep only letters,
    numbers, spaces, hyphens and apostrophes (nothing that markdown or HTML could use)."""
    text = re.sub(r"[^a-z0-9' -]+", " ", str(raw or "").lower())
    words = text.split()[:MAX_ITEM_WORDS]
    return " ".join(words)[:MAX_ITEM_CHARS].strip(" -'")


def _confidence(raw: Any) -> float:
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return 0.0
    return min(max(value, 0.0), 1.0)


def guess_from_text(text: str) -> BinGuess:
    """One chat call: which bin does this typed item go in? Never raises."""
    if not llm.is_configured():
        return BinGuess(failed=True)
    prompt = TEXT_PROMPT.format(bins=bins_for_prompt())
    try:
        data = llm.chat_json(prompt, [{"role": "user", "content": text}], temperature=0)
    except llm.LLMError:
        return BinGuess(failed=True)
    return BinGuess(
        bin=valid_bin(data.get("bin")),
        item=clean_item_name(data.get("item")),
        confidence=_confidence(data.get("confidence")),
    )


def item_from_description(description: str) -> str:
    """The item name at the start of a photo description ("pizza box: a box with...")."""
    name = description.split(":", 1)[0] if ":" in description else description
    return clean_item_name(name)


def guess_from_photo(jpeg: bytes) -> BinGuess:
    """One vision call with the five bin ids as labels. Pass bytes from images.prepare()."""
    result = vision.classify_image(
        jpeg,
        labels=waste.bin_ids(),
        instructions=PHOTO_INSTRUCTIONS.format(bins=bins_for_prompt()),
    )
    return BinGuess(
        bin=valid_bin(result.label),  # classify_image already maps others to "unknown"
        item=item_from_description(result.description),
        confidence=result.confidence,
        failed=result.failed,
    )
