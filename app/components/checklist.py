"""Checklist with download (doc 02 section 5 "Checklist"). Used by RanchoPermit and RanchoGrant.

    checklist(["Plans", "Project value"], key="permit-7", download_name="permit-checklist-shed.md",
              download_text=markdown_from_the_service)

One st.checkbox per item. Each box has its own widget key, so ticks are remembered while
the user stays on the page. The Markdown file is built by the service (a pure function),
so this component only draws.
"""

import streamlit as st


def checklist(items: list[str], key: str, download_name: str, download_text: str) -> None:
    """Draw the items as checkboxes, then a download button for the Markdown text.

    items: short lines from our data (never raw user text).
    key: unique per message, e.g. "permit-checklist-12".
    """
    for index, item in enumerate(items):
        st.checkbox(item, key=f"{key}-item-{index}")
    st.download_button(
        "Download checklist",
        data=download_text,
        file_name=download_name,
        mime="text/markdown",
        icon=":material/download:",
        key=f"{key}-download",
    )
