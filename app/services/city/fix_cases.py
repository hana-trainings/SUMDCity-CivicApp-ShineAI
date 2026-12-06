"""Save a reviewed RanchoFix request as a local demo file (CITY-106, doc 04 section 4.4).

    receipt = fix_cases.submit_request(request)   # FixRequest from the chat

Before anything is written it re-checks, as defense in depth:
1. the safety gate on every text field (each field on its own) -> EmergencyFound
2. the City area check on the ZIP                               -> OutsideCity

Then city_cases.save_city_case("fix", record) writes city_<RCC-id>.json with
`sent_to_city: false`. The photo is never saved: the record only says `photo_attached`.
Nothing is sent to the City.
"""

from typing import Any

from app.models.city_fix import FixCategory, FixEmergency, FixReceipt, FixRequest
from app.services.city import city_area, city_cases, fix_categories, fix_safety

FEATURE = "fix"
VERIFY_DEPARTMENT = "City staff will confirm the department"


class EmergencyFound(Exception):
    """A saved answer describes danger, so no file is written."""

    def __init__(self, info: FixEmergency) -> None:
        super().__init__(info.keyword)
        self.info = info


class OutsideCity(Exception):
    """The ZIP is not in Rancho Cordova, so no file is written. str() is the message."""


def department_text(category: FixCategory) -> str:
    """The department from the data file; unconfirmed ones say City staff will confirm."""
    if category.department_to_verify:
        return f"{category.department} ({VERIFY_DEPARTMENT})"
    return category.department


def location_text(location: str, zip_code: str | None) -> str:
    """The place as typed, plus the ZIP when the place didn't already include it."""
    if zip_code and zip_code not in location:
        return f"{location}, {zip_code}" if location else zip_code
    return location


def _texts(request: FixRequest) -> list[str]:
    return [
        request.description,
        request.location,
        request.contact_name,
        request.contact,
        *request.details.values(),
    ]


def _check_safety(request: FixRequest) -> None:
    """Each field on its own, so words from two answers never combine into a false alarm."""
    for text in _texts(request):
        info = fix_safety.check_emergency(text)
        if info:
            raise EmergencyFound(info)


def _record(request: FixRequest, category: FixCategory, area_status: str, note: str) -> dict:
    contact: dict[str, Any] | None = None
    if request.contact_name or request.contact:
        contact = {"name": request.contact_name, "phone_or_email": request.contact}
    return {
        "category": category.id,
        "category_label": category.label,
        "department": category.department,  # always from fix_categories.json
        "department_to_verify": category.department_to_verify,
        "description": request.description,
        "location": request.location,
        "zip_code": request.zip_code,
        "area_status": area_status,
        "area_note": note,
        "details": dict(request.details),
        "contact": contact,
        "photo_attached": request.photo_attached,
    }


def submit_request(request: FixRequest) -> FixReceipt:
    """Re-check safety and City area, then save. Raises EmergencyFound or OutsideCity."""
    _check_safety(request)
    area = city_area.check_city_area(request.zip_code)
    if not area.can_submit:
        raise OutsideCity(area.message)
    category = fix_categories.get_category(request.category)
    if category is None:
        raise ValueError("Unknown RanchoFix category")
    note = area.message if area.status == "maybe" else ""
    case_id, path = city_cases.save_city_case(
        FEATURE, _record(request, category, area.status, note)
    )
    lines = [
        ("Problem", category.label),
        ("Department", department_text(category)),
        ("Where", location_text(request.location, request.zip_code)),
    ]
    return FixReceipt(
        case_id=case_id,
        lines=lines,
        link_url=city_cases.connect_url(),
        case_file=path.name,
        # Read back what was written, so the download is exactly the saved file.
        case_json=path.read_text(encoding="utf-8"),
    )
