"""Report a street problem (RanchoFix, doc 04 section 4, doc 02 screen S9).

The page only wires things together: photo input above the chat, then the chat panel.
All the logic lives in app/services/city/fix_chat.py.
"""

import streamlit as st

from app.components.chat import chat_panel, get_state
from app.components.city_fix import render_block
from app.components.layout import CITY_CHAT_DISCLAIMER, data_freshness, page_header
from app.components.photo import photo_input
from app.services.city import fix_chat
from app.services.seed_data import last_updated

page_header(
    "Report a street problem",
    "Potholes, damaged sidewalks, graffiti and illegal dumping in Rancho Cordova",
    ":material/construction:",
    "city",
)
data_freshness(last_updated("city/fix_categories.json"))

state = get_state(fix_chat.MODULE_KEY, fix_chat.start)
# The key changes after Start over, so the photo widget comes back empty.
photo = photo_input(fix_chat.photo_key(state))
if photo and fix_chat.is_new_photo(state, photo):
    with st.spinner("Looking at your photo..."):
        fix_chat.handle_photo(state, photo)

chat_panel(
    fix_chat.MODULE_KEY,
    fix_chat.start,
    fix_chat.respond,
    placeholder="Describe the problem and where it is",
    # Late lookup, so the review card always shows the current in-memory photo.
    render_block=lambda block: render_block(block, photo=fix_chat.photo_for_review(state)),
    uses_llm=False,  # typed reports are rule-based; photos explain when OpenAI is missing
    disclaimer=CITY_CHAT_DISCLAIMER,
)
