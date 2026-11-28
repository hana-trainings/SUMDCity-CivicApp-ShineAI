"""RanchoFix categories from data/city/fix_categories.json (doc 04 section 4.2).

    from app.services.city import fix_categories
    fix_categories.load_categories()        # every category, in file order
    fix_categories.get_category("pothole")  # one category, or None

Plain Python, no Streamlit. Departments and questions always come from the data file.
"""

from app.models.city_fix import FixCategory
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
