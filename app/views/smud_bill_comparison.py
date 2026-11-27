"""Bill comparison page (SMUD-201 to 203, doc 02 screen S2).

The page only wires things together: PDF uploader above the chat, then the chat panel.
All the logic lives in app/services/smud/bill_chat.py.
"""

from uuid import uuid4

import streamlit as st

from app.components.chat import chat_panel, get_state
from app.components.layout import page_header
from app.components.smud_bill import render_block
from app.services.smud import bill_chat

MODULE_KEY = "smud_bill"
MAX_PDF_MB = 5  # NFR-SEC-04

page_header(
    "Bill comparison",
    "See how your bill compares with similar homes nearby.",
    ":material/receipt_long:",
    "smud",
)

state = get_state(MODULE_KEY, bill_chat.start)
# A new token after "Start over" gives a fresh, empty uploader (old file is not re-read).
upload_token = state.data.setdefault("upload_token", uuid4().hex[:8])

with st.expander("Have a PDF bill? Upload it", icon=":material/upload_file:"):
    uploaded = st.file_uploader(
        "SMUD bill (PDF)",
        type=["pdf"],
        max_upload_size=MAX_PDF_MB,
        key=f"{MODULE_KEY}_pdf_{upload_token}",
        help="Read in memory only and never saved. Scanned (photo) bills can't be read.",
    )

# Streamlit reruns the page on every click, so remember which files were already read.
processed = state.data.setdefault("processed_files", [])
if uploaded is not None and uploaded.file_id not in processed:
    bill_chat.handle_pdf(state, uploaded.getvalue())
    state.data.setdefault("processed_files", []).append(uploaded.file_id)

chat_panel(
    MODULE_KEY,
    bill_chat.start,
    bill_chat.respond,
    placeholder="e.g. My bill was $145 for 750 kWh, ZIP 95814",
    render_block=render_block,
)
