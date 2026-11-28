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
