"""RanchoFix categories from data/city/fix_categories.json (doc 04 section 4.2).

    from app.services.city import fix_categories
    fix_categories.load_categories()        # every category, in file order
    fix_categories.get_category("pothole")  # one category, or None

Plain Python, no Streamlit. Departments and questions always come from the data file.
"""

from app.models.city_fix import FixCategory
from app.services.city.fix_safety import find_keyword
from app.services.seed_data import load_json

DATA_FILE = "city/fix_categories.json"


def load_categories() -> list[FixCategory]:
    """Every category in the data file, in the same order as the file."""
    return [FixCategory(**item) for item in load_json(DATA_FILE)["categories"]]


def category_ids() -> list[str]:
    return [category.id for category in load_categories()]


def get_category(category_id: str | None) -> FixCategory | None:
    """The category with this id, or None when there is no such category."""
    return next((c for c in load_categories() if c.id == category_id), None)


def detect_categories(text: str) -> list[FixCategory]:
    """Categories whose `keywords` appear in a typed report (rule-based, no AI).

    Uses the same whole-word matching as the safety gate, so "tag" does not match
    "stage" but "potholes" matches "pothole".
    """
    return [c for c in load_categories() if c.keywords and find_keyword(text, c.keywords)]


VISION_RULES = (
    "Describe only what is visible, in 1 to 3 plain sentences. "
    "Never describe people, faces or license plates. "
    "If the photo does not show a street or neighborhood problem (for example a pet, a "
    'selfie, food or the inside of a room), use the label "unknown".'
)


def vision_instructions() -> str:
    """Instructions for vision.classify_image, built from each category's `ai_hint`."""
    lines = [
        "You help residents of Rancho Cordova report street and neighborhood problems.",
        "What each label looks like:",
    ]
    lines += [f"- {category.id}: {category.ai_hint}" for category in load_categories()]
    lines.append(VISION_RULES)
    return "\n".join(lines)
