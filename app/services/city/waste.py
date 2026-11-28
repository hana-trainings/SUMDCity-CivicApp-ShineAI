"""Recycling facts from data/city/waste_guide.json (RanchoGreen, doc 04 section 5).

Plain Python: no Streamlit, no AI. Every bin, tip and site comes from the data file.

    item = find_item("Where does a greasy pizza box go?")
    if item:
        bin_label(item.bin)   # "Organics (green cart)"
"""

import re
from typing import Any

from app.models.city_green import WasteItem
from app.services.seed_data import load_json

GUIDE_FILE = "city/waste_guide.json"

# Generic safety sentences from doc 04 CITY-204 AC1. They are the same for every item, so
# they live here; item-specific advice (like taping lithium batteries) stays in each
# item's `tip` in the data file. The trigger WORDS are in waste_guide.json -> safety.
NOT_IN_CART = "Don't put this in any cart."
DONT_TOUCH = "Don't touch it. Ask an adult to help."
CALL_911_IF = "If it is smoking, leaking or on fire, call 911."
CALL_911_NOW = "If it is smoking, leaking or on fire, move away from it and call 911 now."


def guide() -> dict[str, Any]:
    """The whole waste guide (read-only, cached by load_json)."""
    return load_json(GUIDE_FILE)


def items() -> list[WasteItem]:
    return [WasteItem(**raw) for raw in guide()["items"]]


def bin_ids() -> list[str]:
    """The five bin ids in data order: recycling, organics, garbage, ewaste, hazardous."""
    return list(guide()["bins"])


def bin_info(bin_id: str) -> dict[str, Any]:
    return guide()["bins"][bin_id]


def bin_label(bin_id: str) -> str:
    """The label shown to people, with the cart color in words when the data names one.

    Most labels already say the color ("Recycling (blue cart)"); this only adds it when
    the label doesn't, so the color is never shown by color alone (doc 02 section 11).
    """
    info = bin_info(bin_id)
    label = info["label"]
    color = info.get("cart_color")
    if color and color.lower() not in label.lower():
        label = f"{label} ({color} cart)"
    return label


def normalize(text: str) -> str:
    """Lower case, letters and numbers only, single spaces: "Pizza-Box!" -> "pizza box"."""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).split())


def contains_phrase(text: str, phrase: str) -> bool:
    """True if the whole phrase appears in the text as whole words.

    "s" or "es" may follow, so "plastic bags" still matches "plastic bag", but
    "can" does not match inside "candy".
    """
    norm_phrase = normalize(phrase)
    if not norm_phrase:
        return False
    pattern = rf"\b{re.escape(norm_phrase)}(?:s|es)?\b"
    return re.search(pattern, normalize(text)) is not None


def find_item(text: str) -> WasteItem | None:
    """The data item named in the message (name or alias, case-insensitive), or None.

    When several match, the longest phrase wins: "glass bottle" beats "bottle", and
    "paper towel" beats "paper".
    """
    best: WasteItem | None = None
    best_length = 0
    for item in items():
        for word in item.words:
            if len(word) > best_length and contains_phrase(text, word):
                best, best_length = item, len(word)
    return best


def _safety_words(kind: str) -> list[str]:
    return guide()["safety"][kind]


def _mentions_any(texts: list[str], words: list[str]) -> bool:
    return any(contains_phrase(text, word) for text in texts for word in words)


def safety_lines(text: str, item: WasteItem | None = None, bin_id: str | None = None) -> list[str]:
    """The safety note to show BEFORE the answer (CITY-204), or [] when none is needed.

    Rule-based, so it works without an OpenAI key. Checks the user's words and, when an
    item matched, the item's own name and aliases (so "syringe" and "sharps" both count).
    - Smoking, leaking or on fire -> call 911 now (first line).
    - Item flagged `safety` (or AI-picked hazardous bin) -> "Don't put this in any cart."
    - Sharps, broken glass, fireworks or ammunition -> "Don't touch it. Ask an adult to help."
    """
    texts = [text, *(item.words if item else [])]
    # An AI-picked item that is not in the data has no `safety` flag. Every hazardous item
    # in the data is flagged (tested), so a hazardous bin counts as flagged too.
    flagged = item.safety if item is not None else bin_id == "hazardous"
    emergency = _mentions_any([text], _safety_words("emergency_words"))
    lines: list[str] = []
    if emergency:
        lines.append(CALL_911_NOW)
    if flagged:
        lines.append(NOT_IN_CART)
    if _mentions_any(texts, _safety_words("dont_touch_words")):
        lines.append(DONT_TOUCH)
    if flagged and not emergency:
        lines.append(CALL_911_IF)
    return lines


# ---------- curbside programs and drop-off sites (CITY-203 AC2) ----------

# Bins that never go in a cart: their answers list curbside programs and drop-off sites.
DROPOFF_BINS = ("ewaste", "hazardous")
# The bulky item pickup is the curbside program for electronic waste (its name in the
# data says "includes electronic waste"); no ewaste item names it, so we link it here.
EWASTE_PROGRAM = "bulky"
HAULER_CONTACT = "atlas_disposal"  # city_contacts.json key for questions about an item


def program(program_id: str) -> dict[str, Any] | None:
    for entry in guide()["curbside_programs"]:
        if entry["id"] == program_id:
            return entry
    return None


def programs_for(bin_id: str, item: WasteItem | None = None) -> list[dict[str, Any]]:
    """Curbside programs that fit: the item's own program, and bulky pickup for e-waste."""
    ids: list[str] = []
    if item is not None and item.program:
        ids.append(item.program)
    if bin_id == "ewaste":
        ids.append(EWASTE_PROGRAM)
    found = [program(program_id) for program_id in ids]
    return [entry for entry in found if entry is not None]


def _same_phrase(first: str, second: str) -> bool:
    """Equal after normalizing, allowing a plural "s" or "es" ("oil filter" = "oil filters").

    Stricter than contains_phrase on purpose: "paint thinner" must NOT match a site that
    only accepts "paint".
    """
    a, b = normalize(first), normalize(second)
    return bool(a) and any(x == y + end for x, y in ((a, b), (b, a)) for end in ("", "s", "es"))


def dropoffs_for(words: list[str], no_dropoff: bool = False) -> list[dict[str, Any]]:
    """Drop-off sites whose `accepts` list names the item (name or any alias).

    A site that accepts only a few things (like Kiefer Landfill) appears only for those.
    Items marked `no_dropoff` (fireworks, ammunition) get no sites.
    """
    if no_dropoff:
        return []
    return [
        site
        for site in guide()["dropoff_sites"]
        if any(_same_phrase(word, accepted) for word in words for accepted in site["accepts"])
    ]


def hauler_contact() -> dict[str, Any]:
    """The City's waste hauler (Atlas Disposal) from city_contacts.json."""
    return load_json("city/city_contacts.json")["contacts"][HAULER_CONTACT]
