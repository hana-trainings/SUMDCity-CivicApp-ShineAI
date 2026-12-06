"""Grant navigator (RanchoGrant, doc 04 section 7, doc 02 screen S12).

The page only wires things together. The logic lives in app/services/city/grant_chat.py;
the facts live in data/city/grants.json and city_contacts.json.
"""

import streamlit as st

from app.components.chat import chat_panel
from app.components.city_grant import render_block
from app.components.layout import CITY_CHAT_DISCLAIMER, data_freshness, page_header
from app.services.city import grant_chat, grants
from app.services.seed_data import last_updated

MODULE_KEY = "city_grant"

page_header(
    "Grant navigator",
    "City funding for community groups in Rancho Cordova",
    ":material/volunteer_activism:",
    "city",
)
data_freshness(last_updated("city/grants.json"))

with st.expander("About CEIF", icon=":material/info:"):
    for line in grants.about_lines("ceif"):
        st.markdown(line)

# Eligibility, dates and checklists come from the data, so the page works without an
# OpenAI key. The key only lets the assistant write the draft proposal text.
chat_panel(
    MODULE_KEY,
    grant_chat.start,
    grant_chat.respond,
    placeholder="Tell me about your group or project",
    render_block=render_block,
    uses_llm=False,
    disclaimer=CITY_CHAT_DISCLAIMER,
)
