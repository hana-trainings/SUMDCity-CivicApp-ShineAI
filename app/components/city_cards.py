"""Shared City answer card (doc 02 section 5 "Answer card").

Used by RanchoGreen now, and by RanchoPermit and RanchoGrant later:

    answer_card(
        "Pizza box",
        "Organics (green cart)",
        ["**Tip:** Greasy parts go in the green cart."],
        [("Official guide", "https://...")],
        icon="compost",
        key="green-4",
    )

White card with an `accent-city` left border (styled by key in style.py). The badge shows
an icon AND words, never color alone (doc 02 section 11).
"""

from html import escape

import streamlit as st

OPEN_ICON = ":material/open_in_new:"


def answer_card(
    title: str,
    badge: str,
    lines: list[str],
    links: list[tuple[str, str]] | None = None,
    *,
    icon: str = "info",
    key: str = "main",
    badge_color: str = "violet",
) -> None:
    """Draw one answer card.

    title: shown as plain escaped text, so it may come from the user or the AI.
    badge: short words such as a bin label or "Permit likely required"; `icon` is the
        Material Symbols name drawn next to it (e.g. "recycling").
    lines: short markdown lines. They must come from our data, never raw user text.
    links: (label, url) pairs drawn as official link buttons.
    key: makes the container key unique per message ("answer-card-<key>").
    badge_color: a theme badge color; "violet" is accent-city.
    """
    card_key = f"answer-card-{key}"
    with st.container(key=card_key):
        st.html(f'<p class="ca-answer-title">{escape(title)}</p>')
        st.badge(badge, icon=f":material/{icon}:", color=badge_color)
        for line in lines:
            st.markdown(line)
        for index, (label, url) in enumerate(links or []):
            st.link_button(label, url, icon=OPEN_ICON, key=f"{card_key}-link-{index}")
