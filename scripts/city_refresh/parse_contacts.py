"""Read the Permit Services phone, email and address from the City pages (CITY-704).

Pure functions on page text. Each value is found NEXT TO ITS LABEL (doc 06 B4): we look for the
label, then read the first phone and email in the text right after it. A label that is not on the
page gives "not found", and the old value stays.
"""

import re
from dataclasses import dataclass

from scripts.city_refresh.parse_permits import clean_text

# Pages print phones as "916.851.8760"; the data files use "916-851-8760".
PHONE = re.compile(r"\(?(\d{3})\)?[-. ](\d{3})[-.](\d{4})\b")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
STREET_TYPES = r"(?:Drive|Road|Court|Street|Avenue|Boulevard|Way|Lane|Parkway)"

# How the pages name each contact we refresh (key in city_contacts.json -> contacts).
CONTACT_LABELS = {"permit_services": ["Building and Safety Division"]}
# Where the City Hall street address is printed ("City Hall is located at ...").
ADDRESS_PLACES = {"permit_services": "City Hall"}

# How far after the label (in characters) the phone and email may be.
WINDOW = 250


@dataclass
class ContactValues:
    phone: str | None
    email: str | None


def format_phone(text: str) -> str | None:
    """'916.851.8760' or '(916) 851-8760' -> '916-851-8760'; None when there is no phone."""
    match = PHONE.search(text)
    return "-".join(match.groups()) if match else None


def _values_after(text: str, end: int) -> ContactValues:
    """The first phone and email in the WINDOW characters after position `end`."""
    window = text[end : end + WINDOW]
    email = EMAIL.search(window)
    return ContactValues(phone=format_phone(window), email=email.group(0) if email else None)


def find_contact(text: str, labels: list[str]) -> ContactValues | None:
    """Phone and email printed right after a label; None if no label is on the page.

    A page can name the label more than once (e.g. in its intro and in "Contact Us"), so we look
    after every mention and keep the one with the most details (phone AND email beats one of them).
    """
    text = clean_text(text)
    pattern = "|".join(re.escape(label) for label in labels)
    mentions = [_values_after(text, m.end()) for m in re.finditer(pattern, text, re.IGNORECASE)]
    if not mentions:
        return None
    return max(mentions, key=lambda v: (v.phone is not None) + (v.email is not None))


def find_street_address(text: str, place: str) -> str | None:
    """'City Hall is located at 2729 Prospect Park Drive' -> '2729 Prospect Park Drive'."""
    pattern = (
        re.escape(place)
        + r"[^.]{0,40}?located at\s+(\d+\s+[A-Z][A-Za-z ]*?"
        + STREET_TYPES
        + r")\b"
    )
    match = re.search(pattern, clean_text(text))
    return match.group(1) if match else None
