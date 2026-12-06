"""Rich blocks for the Report Issue chat (doc 02 section 5): emergency panel, confirm card,
case receipt and the pole graffiti coming-soon card.

issue_chat puts {"type": ..., ...} dicts on assistant messages; chat_panel calls
render_block() to draw them. Styling comes from the keyed containers in style.py.
"""

import re
from datetime import datetime
from html import escape
from typing import Any

import streamlit as st

from app.components.layout import coming_soon


def render_block(block: dict[str, Any]) -> None:
    kind = block.get("type")
    if kind == "emergency":
        emergency_panel(block["data"])
    elif kind == "confirm":
        confirm_card(block["rows"], key="confirm_card")
    elif kind == "confirm_old":
        confirm_card(block["rows"], key=None)  # an older card: same look, no styled key
    elif kind == "receipt":
        case_receipt(block["data"])
    elif kind == "coming_soon":
        coming_soon(block["title"], block["text"], block["url"], key=f"coming_soon_{block['id']}")


def _tel_href(number: str) -> str:
    return "tel:" + re.sub(r"[^\d+]", "", number)


def emergency_panel(data: dict[str, Any]) -> None:
    """Heading, numbered safety steps, big tappable phone links (911 first), official links."""
    with st.container(key="emergency_panel"):
        st.subheader(data["heading"], anchor=False)
        steps = "\n".join(f"{n}. {line}" for n, line in enumerate(data["instructions"], 1))
        st.markdown(steps)
        st.markdown("**Call for help**")
        links = []
        for index, phone in enumerate(data["phones"]):
            text = f"{escape(phone['label'])}: {escape(phone['number'])}"
            if index == 0:
                text = f"<strong>Call {escape(phone['number'])} now</strong>"  # 911 first, bold
            links.append(f'<a class="ca-tel" href="{_tel_href(phone["number"])}">{text}</a>')
        st.html("".join(links))
        for link in data["links"]:
            st.link_button(link["label"], link["url"], icon=":material/open_in_new:")


def _row(label: str, value: str) -> str:
    return (
        f'<p class="ca-row-label">{escape(label)}</p>'
        f'<p class="ca-row-value">{escape(str(value))}</p>'
    )


def confirm_card(rows: list[list[str]] | list[tuple[str, str]], key: str | None) -> None:
    with st.container(key=key, border=key is None):
        st.markdown("**Please check your report**")
        left, right = st.columns(2)
        for index, (label, value) in enumerate(rows):
            with left if index % 2 == 0 else right:
                st.html(_row(label, value))


def _friendly_time(iso_text: str) -> str:
    try:
        moment = datetime.fromisoformat(iso_text)
    except ValueError:
        return iso_text
    return f"{moment:%b} {moment.day}, {moment.year} at {moment:%I:%M %p} UTC"


def case_receipt(data: dict[str, Any]) -> None:
    with st.container(key="case_receipt"):
        st.markdown(":material/check_circle: **Report saved**")
        st.html(
            '<p class="ca-row-label">Case ID</p>'
            f'<p class="ca-mono">{escape(data["case_id"])}</p>'
            + _row("Saved", _friendly_time(data["submitted_at"]))
        )
        if data.get("official_form_url"):
            st.link_button(
                "Official SMUD form", data["official_form_url"], icon=":material/open_in_new:"
            )
        if data.get("case_json"):
            st.download_button(
                "Download case file (JSON)",
                data=data["case_json"],
                file_name=data["case_file"],
                mime="application/json",
                icon=":material/download:",
                key=f"case_download_{data['case_id']}",
            )
        st.caption(data["demo_note"])
