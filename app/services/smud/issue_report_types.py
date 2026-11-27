"""Report type detection for Report Issue (SMUD-301 AC2, source spec 6.3.2).

Keywords live in data/smud/issue_keywords.json -> report_types.
"""

import re
from typing import Literal

from app.services.seed_data import load_json

ReportType = Literal["streetlight", "power_theft", "pole_graffiti", "unknown"]

# Short chip answers and everyday phrasing the keyword list does not cover.
STREETLIGHT_PATTERN = re.compile(r"\b(?:dark|broken|out|report)\b.*\b(?:light|lamp)\b")
METER_THEFT_PATTERN = re.compile(r"\b(?:steal|stealing|stole|tamper\w*)\b.*\b(?:power|meter)\b")


def _report_types() -> dict:
    return load_json("smud/issue_keywords.json")["report_types"]


def _matches(norm: str, report_type: str) -> bool:
    return any(keyword in norm for keyword in _report_types()[report_type]["keywords"])


def detect_report_type(text: str) -> ReportType:
    """Which kind of report the message is about. Graffiti is checked first (it is not a form)."""
    norm = " ".join((text or "").lower().split())
    if not norm:
        return "unknown"
    if _matches(norm, "pole_graffiti"):
        return "pole_graffiti"
    if _matches(norm, "power_theft") or METER_THEFT_PATTERN.search(norm):
        return "power_theft"
    if _matches(norm, "streetlight") or STREETLIGHT_PATTERN.search(norm):
        return "streetlight"
    return "unknown"


def pole_graffiti_info() -> dict[str, str]:
    """Label and official link for the coming-soon pole graffiti message (SMUD-306)."""
    graffiti = _report_types()["pole_graffiti"]
    return {"label": graffiti["label"], "url": graffiti["official_url"]}


# ---------------------------------------------------------------------------
# Language helpers shared by both flows (data/README.md: these stay in Python, with tests).
# ---------------------------------------------------------------------------

SKIP_PHRASES = frozenset(
    {"skip", "no", "none", "n/a", "na", "nothing", "pass", "unknown", "nope", "no thanks"}
)
# Partial phrases that also mean "skip", e.g. "I don't know the pole number".
SKIP_CONTAINS = (
    "don't know",
    "dont know",
    "do not know",
    "not sure",
    "can't find",
    "cant find",
    "can't see",
    "cant see",
    "no idea",
    "skip",
    "prefer not",
    "rather not",
)
CONFIRM_PHRASES = frozenset(
    {
        "yes", "y", "yeah", "yep", "confirm", "submit", "submit report", "go ahead", "ok",
        "okay", "sure", "do it", "looks good", "correct", "that's right", "send it",
        "that's correct", "yes submit", "yes, submit", "yes please",
    }
)
PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:\+?1[-.\s]?)?\(?(\d{3})\)?[-.\s]?(\d{3})[-.\s]?(\d{4})(?!\d)"
)
EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")


def normalize(text: str) -> str:
    """Lower case with single spaces and no trailing punctuation."""
    return " ".join((text or "").lower().split()).strip(" .!")


def is_skip(text: str) -> bool:
    norm = normalize(text).replace("’", "'")  # curly apostrophes from phones
    return norm in SKIP_PHRASES or any(phrase in norm for phrase in SKIP_CONTAINS)


# Words that mean "not yet, something needs changing", even after a "yes".
CHANGE_WORDS = frozenset(
    {"change", "fix", "wrong", "edit", "update", "correct", "but", "instead", "no", "not"}
)


def has_change_words(text: str) -> bool:
    """True for "yes but the phone is wrong", "change the address", "not right", ..."""
    words = set(re.findall(r"[a-z']+", normalize(text)))
    return bool(words & CHANGE_WORDS)


def is_confirm(text: str) -> bool:
    """Only a clean "yes" / "submit". Anything that also asks for a change is not a yes."""
    norm = normalize(text)
    if norm in CONFIRM_PHRASES:
        return True
    if has_change_words(text):
        return False
    return norm.startswith(("yes ", "yes,", "yeah ", "submit "))


def smart_title(text: str) -> str:
    """Capitalize words typed in lower case, leave everything else alone.

    "hedgerow dr" -> "Hedgerow Dr", but "21st" stays "21st" and "McClellan" is untouched
    (str.title() would give "21St" and "Mcclellan").
    """
    return " ".join(
        word[0].upper() + word[1:] if word.islower() and word[0].isalpha() else word
        for word in text.split()
    )


def parse_phone(text: str) -> str | None:
    """First 10-digit US phone number in the text, digits only."""
    match = PHONE_PATTERN.search(text or "")
    return "".join(match.groups()) if match else None


def parse_email(text: str) -> str | None:
    match = EMAIL_PATTERN.search(text or "")
    return match.group(0) if match else None
