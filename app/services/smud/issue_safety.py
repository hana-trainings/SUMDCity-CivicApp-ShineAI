"""Report Issue safety gate (SMUD-302, source spec 6.3.1, NFR-SAFE-01..03).

check_emergency() runs on EVERY Report Issue message before anything else. It is plain
keyword matching, so it works without OpenAI. Keywords and issue types come from
data/smud/issue_keywords.json; phones and instructions from emergency_contacts.json.
"""

import re

from app.models.smud_issue import EmergencyInfo, IssueType, PhoneLink, WebLink
from app.services.seed_data import load_json

# Source 6.3.4: "imminent danger language" in a theft report means 911, not a form.
# The patterns live in issue_keywords.json -> emergency.imminent_danger_patterns so the
# trainer can review every safety trigger in one file. A false alarm only shows safety
# advice, so the list leans towards matching.


def _keywords() -> dict:
    return load_json("smud/issue_keywords.json")["emergency"]


def _imminent_danger_patterns() -> list[str]:
    return _keywords()["imminent_danger_patterns"]


def _normalize(text: str) -> str:
    """Lower case, single spaces, underscores as spaces ("downed_line" -> "downed line")."""
    return " ".join((text or "").lower().replace("_", " ").split())


def _kind_for_keyword(keyword: str) -> IssueType:
    """Pick which safety instructions fit a keyword. Anything unclear gets downed-line advice."""
    if "tree" in keyword:
        return IssueType.TREE_ON_LINE
    if "exposed" in keyword or "live wire" in keyword:
        return IssueType.EXPOSED_LINE
    if "pole" in keyword or "support arm" in keyword:
        return IssueType.DAMAGED_EQUIPMENT
    return IssueType.DOWNED_LINE


def detect_emergency_type(text: str) -> IssueType | None:
    """Return the emergency issue type found in the text, or None if it looks safe."""
    norm = _normalize(text)
    if not norm:
        return None
    data = _keywords()
    for issue_type in data["issue_types"]:
        if _normalize(issue_type) in norm:
            return IssueType(issue_type)
    for keyword in data["keywords"]:
        if keyword.lower() in norm:
            return _kind_for_keyword(keyword.lower())
    hazard = _hazard_word_type(norm)
    if hazard:
        return hazard
    if any(re.search(pattern, norm) for pattern in _imminent_danger_patterns()):
        return IssueType.DOWNED_LINE
    return None


def _words(norm: str) -> set[str]:
    """Whole words plus their singular form, so "lines" also counts as "line"."""
    words = set(re.findall(r"[a-z]+", norm))
    singles = {word[:-2] for word in words if word.endswith("es")}
    singles |= {word[:-1] for word in words if word.endswith("s")}
    return words | singles


def _hazard_word_type(norm: str) -> IssueType | None:
    """Catch everyday phrasing the fixed keyword list misses, e.g. "the power lines are down".

    A hazard object (line, wire, pole, meter, tree...) AND a hazard state (down, fell,
    smoking, buzzing...) anywhere in the message, in any order. A tree or branch with a
    line or wire is an emergency on its own. Word lists: issue_keywords.json -> hazard_words.
    """
    groups = _keywords()["hazard_words"]
    words = _words(norm)
    has_tree = bool(words & set(groups["tree_objects"]))
    has_line = bool(words & set(groups["line_objects"]))
    has_state = bool(words & set(groups["states"]))
    if has_tree and has_line:
        return IssueType.TREE_ON_LINE
    if not (has_state and words & set(groups["objects"])):
        return None
    if words & set(groups["exposed_states"]):
        return IssueType.EXPOSED_LINE
    if words & set(groups["equipment_objects"]):
        return IssueType.DAMAGED_EQUIPMENT
    if has_tree:
        return IssueType.TREE_ON_LINE
    return IssueType.DOWNED_LINE


def build_emergency_info(issue_type: IssueType) -> EmergencyInfo:
    """Safety instructions, phones (911 first) and links for the emergency panel."""
    contacts = load_json("smud/emergency_contacts.json")
    key_map = _keywords()["instructions_key_for_type"]
    instructions_key = key_map.get(issue_type.value, "downed_line")  # damaged_equipment -> downed
    instructions = contacts["safety_instructions"].get(
        instructions_key, contacts["safety_instructions"]["downed_line"]
    )
    phones = [
        PhoneLink(label="Emergency", number=contacts["emergency_phone"]),
        PhoneLink(label="SMUD emergency line", number=contacts["smud_emergency_phone"]),
        PhoneLink(label="SMUD outages", number=contacts["smud_outage_phone"]),
        PhoneLink(
            label="Damaged street light (business hours)",
            number=contacts["streetlight_hazardous_phone_business"],
        ),
        PhoneLink(
            label="Damaged street light (after hours)",
            number=contacts["streetlight_hazardous_phone_after_hours"],
        ),
    ]
    links = [
        WebLink(label="SMUD outages", url=contacts["smud_emergency_url"]),
        WebLink(label="Report a street light", url=contacts["smud_streetlight_url"]),
    ]
    return EmergencyInfo(
        issue_type=issue_type, instructions=list(instructions), phones=phones, links=links
    )


def check_emergency(text: str) -> EmergencyInfo | None:
    """The safety gate: EmergencyInfo when the message describes danger, else None."""
    issue_type = detect_emergency_type(text)
    return build_emergency_info(issue_type) if issue_type else None
