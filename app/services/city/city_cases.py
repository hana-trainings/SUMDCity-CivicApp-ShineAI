"""Save a City request as a local demo file (CITY-005, doc 04 section 3.2, NFR-CITY-02).

Nothing is sent to the City. The file goes to get_settings().cases_dir (the same folder and
CASES_DIR rule as SMUD cases) as city_<id>.json, which .gitignore keeps out of git.

    case_id, path = save_city_case("fix", {"category": "pothole", "photo_attached": True})

Photos are NEVER saved (NFR-IMG-02): store only `photo_attached: true/false` in the record.
"""

import json
import secrets
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.config.settings import get_settings
from app.services.seed_data import load_json
from app.utils.log import get_logger

logger = get_logger(__name__)


def new_city_id(now: datetime | None = None) -> str:
    """RCC-YYYYMMDD-XXXXXX, where XXXXXX is 6 random uppercase hex digits."""
    now = now or datetime.now(UTC)
    return f"RCC-{now:%Y%m%d}-{secrets.token_hex(3).upper()}"


def connect_url() -> str:
    """Rancho Cordova Connect, where residents report a problem to the City for real."""
    return load_json("city/city_contacts.json")["links"]["rancho_cordova_connect"]["url"]


def _check_no_binary(record: dict[str, Any]) -> None:
    """Refuse raw bytes (for example a photo) so they can never end up in a case file."""
    for name, value in record.items():
        if isinstance(value, bytes | bytearray):
            raise ValueError(f"Case field '{name}' holds binary data; photos are never saved")


def save_city_case(feature: str, record: dict[str, Any]) -> tuple[str, Path]:
    """Write city_<id>.json and return (case_id, path to the file).

    `feature` is the tool's short name ("fix", "green", ...). `record` holds the request
    fields; it must be JSON-friendly. The ID, feature, time and `sent_to_city: false` are
    added here and always win over the same keys in `record`.
    """
    _check_no_binary(record)
    now = datetime.now(UTC)
    case_id = new_city_id(now)
    data = {
        **record,
        "case_id": case_id,
        "feature": feature,
        "saved_at": now.isoformat(),
        "status": "saved_locally",
        "sent_to_city": False,
        "source": "Civic App educational demo",
    }
    folder = get_settings().cases_dir
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"city_{case_id}.json"
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    logger.info("City case saved: %s feature=%s", case_id, feature)  # no personal data
    return case_id, path
