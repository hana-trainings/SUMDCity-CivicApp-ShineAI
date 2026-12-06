"""City area check: is this ZIP in Rancho Cordova? (CITY-002, doc 04 section 3.2)

The ZIP lists and messages live in data/city/city_area.json. A ZIP is only a hint:
Rancho Cordova shares some ZIPs with Sacramento County and the City of Sacramento, and the
official answer for an address is the County Parcel Viewer (check_address_url()).

    from app.services.city.city_area import check_city_area
    result = check_city_area("2729 Prospect Park Dr, Rancho Cordova, CA 95670")
    result.status   # "inside" | "maybe" | "outside" | "no_zip"
    result.message  # show this to the user
"""

from app.models.city_area import CityAreaCheck
from app.services.seed_data import load_json
from app.services.territory import ZIP_PATTERN

DATA_FILE = "city/city_area.json"


def _area_data() -> dict:
    return load_json(DATA_FILE)


def check_address_url() -> str:
    """The County Parcel Viewer, where a resident can check an exact address."""
    return _area_data()["check_address_url"]


def find_zip(text: str) -> str | None:
    """The ZIP in the text: the LAST 5-digit number (ZIP+4 is fine), or None.

    Why the last one and not territory.extract_zip (the first)? In "10850 Gold Center Dr,
    Rancho Cordova, CA 95670" the house number is also 5 digits; the ZIP comes at the end.
    """
    matches = ZIP_PATTERN.findall(text or "")
    return matches[-1][0] if matches else None


def check_city_area(text: str) -> CityAreaCheck:
    """Find the ZIP in an address, a cross-streets answer or a bare ZIP, and classify it."""
    data = _area_data()
    messages = data["messages"]
    zip_code = find_zip(text)
    if zip_code is None:
        return CityAreaCheck(status="no_zip", message=messages["no_zip"])
    if zip_code in data["core_zips"]:
        status = "inside"
    elif zip_code in data["shared_zips"]:
        status = "maybe"
    else:
        status = "outside"
    return CityAreaCheck(status=status, zip_code=zip_code, message=messages[status])
