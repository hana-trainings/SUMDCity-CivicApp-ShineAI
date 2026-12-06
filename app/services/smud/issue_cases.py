"""Save a confirmed report as a local demo case file (SMUD-305, source spec 6.3.5).

Nothing is sent to SMUD. The file goes to get_settings().cases_dir
(data/submitted_cases/ by default, or the CASES_DIR setting).
"""

import json
import secrets
from datetime import UTC, datetime

from app.config.settings import get_settings
from app.models.smud_issue import (
    CaseReceipt,
    IssueType,
    PowerTheftReport,
    ReportKind,
    StreetlightReport,
)
from app.services import territory
from app.services.seed_data import load_json
from app.utils.log import get_logger

logger = get_logger(__name__)

# Which issue_forms.json entry holds the official link for each report kind.
FORM_KEYS = {"streetlight": "streetlight_out", "power_theft": "power_theft"}


class OutOfTerritoryError(Exception):
    """The report's address is not in SMUD's service area, so no case is written."""


def new_case_id(now: datetime | None = None) -> str:
    """SMUD-YYYYMMDD-XXXXXX, where XXXXXX is 6 random uppercase hex digits."""
    now = now or datetime.now(UTC)
    return f"SMUD-{now:%Y%m%d}-{secrets.token_hex(3).upper()}"


def official_form_url(kind: ReportKind) -> str | None:
    """The official SMUD form link from issue_forms.json, or None if the seed has none."""
    form = load_json("smud/issue_forms.json")["forms"].get(FORM_KEYS[kind], {})
    return form.get("official_url")


def submit_case(kind: ReportKind, report: StreetlightReport | PowerTheftReport) -> CaseReceipt:
    """Re-check territory, then write case_<id>.json. Raises OutOfTerritoryError."""
    check = territory.check_location(*report.territory_parts())
    if not check.in_territory:
        raise OutOfTerritoryError(check.message)

    now = datetime.now(UTC)
    case_id = new_case_id(now)
    folder = get_settings().cases_dir
    folder.mkdir(parents=True, exist_ok=True)
    case_file = folder / f"case_{case_id}.json"
    url = official_form_url(kind)
    issue_type = IssueType.STREETLIGHT_OUT if kind == "streetlight" else IssueType.POWER_THEFT
    record = {
        "case_id": case_id,
        "submitted_at": now.isoformat(),
        "report_type": kind,
        "issue_type": issue_type.value,
        "status": "saved_locally",
        "sent_to_smud": False,
        "official_form_url": url,
        "source": "Civic App educational demo",
        "report": report.model_dump(),
    }
    case_json = json.dumps(record, indent=2)
    case_file.write_text(case_json, encoding="utf-8")
    logger.info("Report Issue case saved: %s type=%s", case_id, kind)  # no personal data

    return CaseReceipt(
        case_id=case_id,
        tracking_number=case_id,
        report_type=kind,
        submitted_at=now.isoformat(),
        official_form_url=url,
        case_file=case_file.name,
        case_json=case_json,
    )
