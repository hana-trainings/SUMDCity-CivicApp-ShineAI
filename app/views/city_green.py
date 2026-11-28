"""Recycling helper (RanchoGreen, doc 04 section 5, doc 02 screen S10).

Coming soon until the RanchoGreen stories (CITY-201 onward) are built.
"""

from app.components.layout import coming_soon, data_freshness, page_header
from app.services.seed_data import last_updated

page_header(
    "Recycling helper",
    "Find out which cart or drop-off site an item belongs in",
    ":material/recycling:",
    "city",
)
data_freshness(last_updated("city/waste_guide.json"))
coming_soon(
    "Recycling helper is on the way.",
    "Soon you can name an item or send a photo and learn which cart it goes in.",
)
