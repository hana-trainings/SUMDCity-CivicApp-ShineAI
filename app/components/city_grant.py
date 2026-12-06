"""Result blocks for the Grant navigator (RanchoGrant, doc 02 screen S12).

render_block(block) is passed to chat_panel. It draws:
- "grant_programs": every program, best match first; "likely not eligible" ones are
  collapsed in an expander (CITY-405).
- "grant_result": one program's preliminary result card (CITY-404).
- "grant_deadlines": dates, earlier deadline and reporting, with "Data last refreshed" (CITY-407).
- "grant_checklist": checkboxes plus a Markdown download (CITY-406).
- "grant_draft": editable draft labeled "Draft" plus a Markdown download (CITY-408, CITY-409).

Every fact in a block comes from data/city/ through app/services/city/grants.py.
"""

from datetime import date
from typing import Any

import streamlit as st

from app.components.checklist import checklist
from app.components.city_cards import answer_card
from app.components.layout import data_freshness
from app.services.city import grants


def _card(row: dict[str, Any], key: str) -> None:
    answer_card(
        row["name"],
        row["badge"],
        row["lines"],
        row["links"],
        icon=row["icon"],
        key=key,
        badge_color=row["color"],
    )


def _programs(block: dict[str, Any]) -> None:
    rows = block["rows"]
    shown = [row for row in rows if row["result"] != "likely_not_eligible"]
    hidden = [row for row in rows if row["result"] == "likely_not_eligible"]
    for row in shown:
        _card(row, f"grant-{block['id']}-{row['id']}")
    if hidden:
        with st.expander(f"Likely not eligible ({len(hidden)})", icon=":material/cancel:"):
            for row in hidden:
                _card(row, f"grant-{block['id']}-{row['id']}")
    st.caption(block["confirm"])


def _draft(block: dict[str, Any]) -> None:
    st.badge(block["label"], icon=":material/edit_note:", color="orange")
    if block.get("note"):
        st.caption(block["note"])
    edited = st.text_area(
        "Your draft (you can edit it)",
        value=block["text"],
        height=400,
        key=f"grant-draft-{block['id']}",
    )
    program = grants.get_program(block["program_id"])
    if program is None:
        return
    st.download_button(
        "Download draft",
        data=grants.draft_markdown(program, block["project_name"], edited, date.today()),
        file_name=block["file_name"],
        mime="text/markdown",
        icon=":material/download:",
        key=f"grant-draft-{block['id']}-download",
    )


def render_block(block: dict[str, Any]) -> None:
    kind = block.get("type")
    if kind == "grant_programs":
        _programs(block)
    elif kind == "grant_result":
        _card(block, f"grant-result-{block['block_id']}")
    elif kind == "grant_deadlines":
        _card(block, f"grant-deadlines-{block['id']}")
        data_freshness(block["last_updated"])
    elif kind == "grant_checklist":
        checklist(
            block["items"],
            key=f"grant-checklist-{block['id']}",
            download_name=block["file_name"],
            download_text=block["markdown"],
        )
    elif kind == "grant_draft":
        _draft(block)
