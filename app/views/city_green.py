"""Recycling helper (RanchoGreen, doc 04 section 5, doc 02 screen S10).

The page only wires things together. All the logic lives in
app/services/city/green_chat.py; the facts live in data/city/waste_guide.json.
"""

from app.components.chat import chat_panel
from app.components.layout import CITY_CHAT_DISCLAIMER, data_freshness, page_header
from app.services.city import green_chat
from app.services.seed_data import last_updated

MODULE_KEY = "city_green"

page_header(
    "Recycling helper",
    "Find out which cart or drop-off site an item belongs in",
    ":material/recycling:",
    "city",
)
data_freshness(last_updated("city/waste_guide.json"))

# Typed items are answered from the data file, so the page works without an OpenAI key.
chat_panel(
    MODULE_KEY,
    green_chat.start,
    green_chat.respond,
    placeholder="What do you want to throw away?",
    uses_llm=False,
    disclaimer=CITY_CHAT_DISCLAIMER,
)
