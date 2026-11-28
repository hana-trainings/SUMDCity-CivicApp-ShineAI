"""Result blocks for the Recycling helper (RanchoGreen, doc 02 screen S10).

render_block(block) is passed to chat_panel. It draws:
- "green_bin_guide": one short section per bin (icon and label, rules, examples).

All text comes from data/city/waste_guide.json.
"""

from typing import Any

import streamlit as st

MAX_EXAMPLES = 3


def _bin_guide(block: dict[str, Any]) -> None:
    for entry in block.get("bins", []):
        st.markdown(f":material/{entry['icon']}: **{entry['label']}**")
        st.caption(entry["rules"])
        examples = entry.get("yes", [])[:MAX_EXAMPLES]
        if examples:
            st.caption("For example: " + "; ".join(examples))


def render_block(block: dict[str, Any]) -> None:
    if block.get("type") == "green_bin_guide":
        _bin_guide(block)
