"""Rich blocks for the RanchoFix chat (doc 02 section 5, screen S9): emergency panel,
review card and the City receipt.

fix_chat puts {"type": ..., ...} dicts on assistant messages; chat_panel calls
render_block() to draw them. Styling comes from the keyed containers in style.py: the
"emergency_panel_city" key reuses the SMUD emergency panel look
([class*="st-key-emergency_panel"]) and the review card reuses the "confirm_card" key
(each page draws only one of them), so no new CSS is needed.
"""

import re
from html import escape
from typing import Any

import streamlit as st

from app.components.city_receipt import city_receipt

PHOTO_WIDTH = 160


def render_block(block: dict[str, Any], photo: bytes | None = None) -> None:
    """Draw one block. `photo` is the in-memory photo for the review thumbnail."""
    kind = block.get("type")
    if kind == "emergency":
        city_emergency_panel(block["data"])
    elif kind == "fix_review":
        review_card(block["rows"], photo if block.get("has_photo") else None, "confirm_card")
    elif kind == "fix_review_old":
        review_card(block["rows"], None, key=None)  # an older card: same rows, no styled key
    elif kind == "fix_receipt":
        data = block["data"]
        # Older receipts in a running session may have no saved JSON: then no button.
        download = (data["case_file"], data["case_json"]) if data.get("case_json") else None
        city_receipt(
            data["case_id"],
            [tuple(line) for line in data["lines"]],
            data["link_url"],
            download=download,
        )


def _row(label: str, value: str) -> str:
    return (
        f'<p class="ca-row-label">{escape(label)}</p>'
        f'<p class="ca-row-value">{escape(str(value))}</p>'
    )


def review_card(rows: list[list[str]], photo: bytes | None, key: str | None) -> None:
    """ "Please check your request": label/value rows (escaped) and a photo thumbnail."""
    with st.container(key=key, border=key is None):
        st.markdown("**Please check your request**")
        st.html("".join(_row(label, value) for label, value in rows))
        if photo:
            st.image(photo, width=PHOTO_WIDTH, caption="Your photo (not saved)")
        else:
            st.html(_row("Photo", "No photo"))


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
