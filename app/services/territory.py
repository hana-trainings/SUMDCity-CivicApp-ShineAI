"""SMUD service territory check (CORE-04, source spec section 7.1).

There is no public SMUD address API, so the demo uses ZIP allow/deny lists from
data/smud/smud_territory.json. Rules, in order:
1. Find the ZIP with  \\b(\\d{5})(-\\d{4})?\\b
2. ZIP in excluded_zips                       -> out
3. ZIP in smud_zips, or starts with "958"     -> in
4. ZIP starts with 956/957 but not allowlisted -> out
5. anything else                              -> out
6. Address text contains an excluded city keyword -> out, even if the ZIP looks fine
City features can reuse this module: Rancho Cordova (95670, 95742) is in SMUD territory.
"""

import re
from dataclasses import dataclass

from app.services.seed_data import load_json

ZIP_PATTERN = re.compile(r"\b(\d{5})(-\d{4})?\b")

OUT_OF_AREA_MESSAGE = (
    "That location doesn't look like it's in SMUD's service area, so I can't use it here. "
    "Your bill shows your utility, or you can check your address on SMUD's site."
)
MISSING_ZIP_MESSAGE = "I need a 5-digit ZIP code for that, for example 95814."


@dataclass(frozen=True)
class TerritoryCheck:
    in_territory: bool
    zip_code: str | None
    message: str = ""  # plain-English reason when not in territory


def _territory_data() -> dict:
    return load_json("smud/smud_territory.json")


def official_lookup_url() -> str:
    """SMUD's own address lookup page (display only)."""
    return _territory_data()["official_lookup_url"]


def extract_zip(text: str) -> str | None:
    """Return the first 5-digit ZIP in the text, or None."""
    match = ZIP_PATTERN.search(text or "")
    return match.group(1) if match else None


def _zip_in_territory(zip_code: str) -> bool:
    data = _territory_data()
    if zip_code in data["excluded_zips"]:
        return False
    if zip_code in data["smud_zips"]:
        return True
    # Rule 4 (956/957 not allowlisted) and rule 5 both mean "out", so only 958 remains.
    return zip_code.startswith(tuple(data["smud_zip_prefixes"]))


def check_address(text: str) -> TerritoryCheck:
    """Check an address, a "City - ZIP" choice, or a bare ZIP against all six rules.

    Rule 6 reads the WHOLE text here, so a street like "Roseville Rd" also counts.
    When you know which part is the city, use check_location() instead.
    """
    return check_location(text)


def check_location(zip_text: str, city: str | None = None) -> TerritoryCheck:
    """Like check_address, but the city keyword rule (6) reads only `city` when given.

    Report Issue knows the city separately (a "City - ZIP" chip or a city answer), so
    "5000 Roseville Rd, North Highlands - 95660" is judged by "North Highlands" only.
    """
    zip_code = extract_zip(zip_text)
    if zip_code is None:
        return TerritoryCheck(False, None, MISSING_ZIP_MESSAGE)
    if not _zip_in_territory(zip_code):
        return TerritoryCheck(False, zip_code, OUT_OF_AREA_MESSAGE)
    city_text = (zip_text if city is None else city).lower()
    if any(keyword in city_text for keyword in _territory_data()["excluded_city_keywords"]):
        return TerritoryCheck(False, zip_code, OUT_OF_AREA_MESSAGE)
    return TerritoryCheck(True, zip_code)


def check_zip(zip_code: str) -> TerritoryCheck:
    """Check a ZIP typed on its own (Bill Comparison)."""
    digits = re.sub(r"\D", "", zip_code or "")
    if len(digits) < 5:
        return TerritoryCheck(False, None, MISSING_ZIP_MESSAGE)
    return check_address(digits[:5])


def filter_city_zip_choices(choices: list[str]) -> list[str]:
    """Keep only "City - ZIP" choices inside SMUD territory (CORE-04 AC5).

    The streetlight seed lists Roseville and Folsom 95762, which the rules reject;
    we never offer a chip the app would then refuse.
    """
    return [choice for choice in choices if check_address(choice).in_territory]
