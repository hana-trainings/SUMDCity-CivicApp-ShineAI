"""Rich blocks for the RanchoFix chat (doc 02 section 5, screen S9): emergency panel.

fix_chat puts {"type": ..., ...} dicts on assistant messages; chat_panel calls
render_block() to draw them. Styling comes from the keyed containers in style.py: the
"emergency_panel_city" key reuses the SMUD emergency panel look
([class*="st-key-emergency_panel"]), so no new CSS is needed.
"""

import re
from html import escape
from typing import Any

import streamlit as st


def render_block(block: dict[str, Any]) -> None:
    kind = block.get("type")
    if kind == "emergency":
        city_emergency_panel(block["data"])


def _tel_href(number: str) -> str:
    return "tel:" + re.sub(r"[^\d+]", "", number)


def city_emergency_panel(data: dict[str, Any]) -> None:
    """Title, numbered safety steps, big tappable phone links (911 first), SMUD note."""
    with st.container(key="emergency_panel_city"):
        st.subheader(data["title"], anchor=False)
        st.markdown("\n".join(f"{n}. {step}" for n, step in enumerate(data["steps"], 1)))
        st.markdown("**Call for help**")
        links = []
        for index, phone in enumerate(data["phones"]):
            number = escape(phone["number"])
            text = f"{escape(phone['label'])}: {number}"
            if index == 0:
                text = f"<strong>Call {number} now</strong>"  # 911 first, bold
            links.append(f'<a class="ca-tel" href="{_tel_href(phone["number"])}">{text}</a><br>')
        st.html("".join(links))
        if data.get("power_line"):
            st.markdown(f":material/bolt: {data['power_line_note']}")
            if data.get("smud_page"):
                st.page_link(
                    data["smud_page"],
                    label="SMUD Report an issue",
                    icon=":material/arrow_forward:",
                )
