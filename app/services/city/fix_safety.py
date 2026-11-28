"""RanchoFix safety gate (CITY-103, doc 04 section 4.3, NFR-CITY-05).

check_emergency() runs on EVERY typed message and EVERY AI photo description before
anything else. It is plain keyword matching, so it works without OpenAI. The keywords,
panel text and phone keys live in data/city/fix_safety.json; the phone numbers come from
data/city/city_contacts.json.

How a keyword matches (decided for CITY-103, safety beats convenience):
- Case and punctuation are ignored ("Water-main!" matches "water main").
- Whole words only, so "fire" does NOT match "firefighter", "fireworks" or "campfire".
  It DOES match "fire hydrant": a broken hydrant often means water gushing, so a false
  alarm there is acceptable. A false alarm only shows safety advice; a miss could hurt.
- Simple word endings count: "fires", "accidents", "smoking", "smoky", "sinkholes".
- In a phrase, ONE extra word may sit between the keyword's words, so everyday wording
  still matches: "the power lines are down", "traffic light is out", "smell of gas".
- "someone's hurt" is read as "someone is hurt".
"""

import re
from functools import lru_cache

from app.config import routes
from app.models.city_fix import FixEmergency, FixPhone
from app.services.seed_data import load_json

SAFETY_FILE = "city/fix_safety.json"
CONTACTS_FILE = "city/city_contacts.json"

# Endings a word may have: "fire" -> "fires", "crash" -> "crashes", "flood" -> "flooded"...
_ENDINGS = r"(?:s|es|d|ed|ing|y)?"
# Between two words of a phrase: a space, optionally one more word and a space.
_GAP = r" (?:[a-z0-9]+ )?"


def _safety() -> dict:
    return load_json(SAFETY_FILE)


def normalize(text: str) -> str:
    """Lower case, letters and digits only, single spaces; "someone's" -> "someone is"."""
    lowered = (text or "").lower().replace("’", "'").replace("'s ", " is ")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", lowered).split())


def _word_pattern(word: str) -> str:
    """One keyword word plus simple endings. "smoke" also matches "smoking" and "smoky"."""
    options = [re.escape(word) + _ENDINGS]
    if word.endswith("e"):
        options.append(re.escape(word[:-1]) + r"(?:ing|y)")
    return "(?:" + "|".join(options) + ")"


@lru_cache(maxsize=256)
def _keyword_regex(keyword: str) -> re.Pattern[str]:
    words = normalize(keyword).split()
    body = _GAP.join(_word_pattern(word) for word in words)
    return re.compile(rf"\b{body}\b")


def find_keyword(text: str, keywords: list[str]) -> str | None:
    """The first keyword found in the text (rules above), or None."""
    norm = normalize(text)
    if not norm:
        return None
    return next((kw for kw in keywords if _keyword_regex(kw).search(norm)), None)


def _phone(entry: dict) -> FixPhone:
    """A panel phone: {"contact": "emergency"} is 911, {"contact_key": ...} a City contact."""
    contacts = load_json(CONTACTS_FILE)
    if entry.get("contact") == "emergency":
        number = contacts["emergency"]["phone"]
    else:
        number = contacts["contacts"][entry["contact_key"]]["phone"]
    return FixPhone(label=entry["label"], number=number)


def build_emergency(keyword: str, power_line: bool = False) -> FixEmergency:
    """The emergency panel content: steps, phones (911 first) and the SMUD note if needed."""
    panel = _safety()["panel"]
    phones = [_phone(entry) for entry in panel["phones"]]
    # 911 first, always (NFR-SAFE-03), even if someone reorders the data file.
    phones.sort(key=lambda phone: phone.number != "911")
    return FixEmergency(
        title=panel["title"],
        steps=list(panel["steps"]),
        phones=phones,
        keyword=keyword,
        power_line=power_line,
        power_line_note=panel["power_line_extra"] if power_line else "",
        smud_page=routes.SMUD_ISSUE if power_line else None,
    )


def find_hazard_group(text: str, groups: list[dict]) -> dict | None:
    """The first word group whose every word list has a match in the text, or None.

    Exact phrases miss everyday wording like "a tree fell and is blocking the road", so a
    group only needs one word from each list, in any order (same idea as SMUD hazard_words).
    """
    return next(
        (group for group in groups if all(find_keyword(text, words) for words in group["all_of"])),
        None,
    )


def check_emergency(text: str) -> FixEmergency | None:
    """The safety gate: FixEmergency when the text describes danger, else None."""
    data = _safety()
    groups = data.get("hazard_groups", [])
    # Check power-line words first, so a downed line always gets the SMUD note.
    power_keyword = find_keyword(text, data["power_line_keywords"])
    if power_keyword:
        return build_emergency(power_keyword, power_line=True)
    power_group = find_hazard_group(text, [g for g in groups if g.get("power_line")])
    if power_group:
        return build_emergency(power_group["name"], power_line=True)
    keyword = find_keyword(text, data["keywords"])
    if keyword:
        return build_emergency(keyword)
    group = find_hazard_group(text, [g for g in groups if not g.get("power_line")])
    return build_emergency(group["name"]) if group else None
