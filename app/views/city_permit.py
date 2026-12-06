"""Permit helper (RanchoPermit, doc 04 section 6, doc 02 screen S11).

The page only wires things together. The logic lives in app/services/city/permit_chat.py;
the facts live in data/city/permits.json and city_contacts.json.
"""

from app.components.chat import chat_panel
from app.components.city_permit import render_block
from app.components.layout import CITY_CHAT_DISCLAIMER, data_freshness, page_header
from app.services.city import permit_chat
from app.services.seed_data import last_updated

MODULE_KEY = "city_permit"

page_header(
    "Permit helper",
    "Check if your home project may need a City permit",
    ":material/assignment:",
    "city",
)
data_freshness(last_updated("city/permits.json"))

# Answers come from the data file, so the page works without an OpenAI key. The key only
# adds the "unusual wording" match and answers to free follow-up questions.
chat_panel(
    MODULE_KEY,
    permit_chat.start,
    permit_chat.respond,
    placeholder="Describe your home project",
    render_block=render_block,
    uses_llm=False,
    disclaimer=CITY_CHAT_DISCLAIMER,
)
