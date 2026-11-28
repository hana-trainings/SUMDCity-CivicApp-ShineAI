"""Result blocks for the Recycling helper (RanchoGreen, doc 02 screen S10).

render_block(block) is passed to chat_panel. It draws:
- "green_answer": the answer card (item, bin badge with icon and words, tip, cart rules)
  plus curbside programs and drop-off sites for e-waste and hazardous items (CITY-203).
- "green_bin_guide": one short section per bin (icon and label, rules, examples).

Everything except the card title comes from data/city/ files. The title may be the AI's
name for the item, so answer_card escapes it.
"""

from typing import Any

import streamlit as st

from app.components.city_cards import answer_card
from app.components.layout import friendly_date

MAX_EXAMPLES = 3
FEEDBACK_QUESTION = "Was this helpful?"


def _md(text: str) -> str:
    """Data text is trusted, but "$" would still turn into math in st.markdown."""
    return text.replace("$", r"\$")


def phone_link(phone: str) -> str:
    """A tappable phone link in markdown, e.g. [916-875-5555](tel:916-875-5555)."""
    return f":material/call: [{phone}](tel:{phone})"


def _site_line(site: dict[str, Any]) -> str:
    """Name, address, hours, phone link and limits, as one markdown block."""
    parts = [f"**{_md(site['name'])}**", _md(site["address"]), f"Hours: {_md(site['hours'])}"]
    parts.append(phone_link(site["phone"]))
    if site.get("limits"):
        parts.append(_md(site["limits"]))
    return "  \n".join(parts)  # two spaces + newline = line break inside one paragraph


def answer_lines(block: dict[str, Any]) -> list[str]:
    """The card's lines, in reading order. Kept separate so tests can check them."""
    lines = []
    if block.get("tip"):
        lines.append(f"**Tip:** {_md(block['tip'])}")
    lines.append(f"**How:** {_md(block['rules'])}")
    if block.get("schedule"):
        lines.append(f"**Pickup:** {_md(block['schedule'])}")
    if block.get("inferred"):
        lines.append(f"*Note: {_md(block['inferred'])}*")
    for program in block.get("programs", []):
        lines.append(f"**Curbside: {_md(program['name'])}.** {_md(program['how'])}")
    sites = block.get("sites", [])
    if sites:
        lines.append("**Drop-off sites (free):**")
        lines.extend(_site_line(site) for site in sites)
    if block.get("no_dropoff"):
        lines.append("No drop-off site in our list takes this item.")
    contact = block.get("help_contact")
    if contact:
        lines.append(
            f"Not sure where to take it? Ask {_md(contact['name'])}: {phone_link(contact['phone'])}"
        )
    return lines


def _answer(block: dict[str, Any]) -> None:
    answer_card(
        block["title"],
        block["bin_label"],
        answer_lines(block),
        [("Official guide", block["source_url"])],
        icon=block["bin_icon"],
        key=f"green-{block.get('id', 0)}",
    )
    st.caption(f"Data last updated: {friendly_date(block['last_updated'])}")
    if block.get("ask_feedback"):
        st.markdown(FEEDBACK_QUESTION)


def _bin_guide(block: dict[str, Any]) -> None:
    for entry in block.get("bins", []):
        st.markdown(f":material/{entry['icon']}: **{entry['label']}**")
        st.caption(entry["rules"])
        examples = entry.get("yes", [])[:MAX_EXAMPLES]
        if examples:
            st.caption("For example: " + "; ".join(examples))


def render_block(block: dict[str, Any]) -> None:
    if block.get("type") == "green_answer":
        _answer(block)
    elif block.get("type") == "green_bin_guide":
        _bin_guide(block)
