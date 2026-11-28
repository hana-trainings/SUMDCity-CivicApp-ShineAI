"""Recycling helper (RanchoGreen, doc 04 section 5, doc 02 screen S10).

The page only wires things together: photo input above the chat, then the chat panel.
All the logic lives in app/services/city/green_chat.py; the facts live in
data/city/waste_guide.json.
"""

import streamlit as st

from app.components.chat import chat_panel, get_state
from app.components.city_green import render_block
from app.components.layout import CITY_CHAT_DISCLAIMER, data_freshness, page_header
from app.components.photo import photo_input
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

state = get_state(MODULE_KEY, green_chat.start)
# The token changes on "Start over", which gives a fresh, empty photo input.
photo = photo_input(f"{MODULE_KEY}_photo_{state.data.get('photo_token', '')}")
if photo:
    with st.spinner("Looking at your photo..."):
        green_chat.handle_photo(state, photo)

# Typed items are answered from the data file, so the page works without an OpenAI key.
chat_panel(
    MODULE_KEY,
    green_chat.start,
    green_chat.respond,
    placeholder="What do you want to throw away?",
    render_block=render_block,
    uses_llm=False,
    disclaimer=CITY_CHAT_DISCLAIMER,
)
