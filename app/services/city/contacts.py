"""City contacts and the "preliminary" line shared by the Permit helper and Grant navigator.

Phone numbers, emails and hours live in data/city/city_contacts.json (never in Python).
"""

from typing import Any

from app.services.seed_data import load_json

CONTACTS_FILE = "city/city_contacts.json"

# Every permit and grant answer ends with this line (doc 04 section 3.4, NFR-CITY-03).
CONFIRM_LINE = "Preliminary information only. Confirm with the City before you start or apply."


def contact(key: str) -> dict[str, Any]:
    """One contact by its key, e.g. contact("permit_services"). Raises KeyError if missing."""
    return load_json(CONTACTS_FILE)["contacts"][key]


def link(key: str) -> dict[str, Any]:
    """One shared link by its key, e.g. link("rancho_cordova_online") -> {"label", "url"}."""
    return load_json(CONTACTS_FILE)["links"][key]


def phone_markdown(phone: str) -> str:
    """A tappable phone link in markdown: [916-851-8760](tel:916-851-8760)."""
    return f"[{phone}](tel:{phone})"


def email_markdown(email: str) -> str:
    """A tappable email link in markdown: [name@city.org](mailto:name@city.org)."""
    return f"[{email}](mailto:{email})"
