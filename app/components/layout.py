"""Shared layout pieces used on every page (doc 02 section 5).

Pages call these; they never write CSS or raw HTML themselves.
"""

from datetime import date
from html import escape
from typing import Literal

import streamlit as st

from app.services.seed_data import data_vintage as _data_vintage

Section = Literal["home", "smud", "city"]

APP_NAME = "Civic App"
SECTION_LABELS = {
    "home": "SMUD energy tools and City services",
    "smud": "SMUD",
    "city": "Rancho Cordova",
}

DISCLAIMER_LINES = (
    "Educational prototype for SMUD demonstration and cohort learning. "
    "Not official SMUD or City software.",
    "Estimates and preliminary eligibility only.",
    "Reports are saved on this computer for the demo and are **not** sent to SMUD.",
)
# One line under the chat input, like "ChatGPT can make mistakes" (doc 02 section 7).
CHAT_DISCLAIMER = (
    "Educational demo. Not official SMUD or City software. "
    "Estimates only; reports aren't sent to SMUD."
)
# City chat pages use this line instead (CITY-007, doc 04 section 3.4, doc 02 section 9.3).
CITY_CHAT_DISCLAIMER = (
    "Educational demo. Not official City of Rancho Cordova software. "
    "Demo reference numbers are not real and nothing is sent to the City."
)
# Tooltip for the City "Data last refreshed" caption (doc 04 section 3.3). {date} is filled in.
DATA_FRESHNESS_HELP = (
    "This information was copied from official City pages on {date}. "
    "It may have changed since then. Check the official page or call the City "
    "before you rely on it."
)
# Set during a run when a chat page already showed CHAT_DISCLAIMER, so the shell skips
# the big footer box (it would otherwise appear between the chat and the input).
_DISCLAIMER_SHOWN_KEY = "_chat_disclaimer_shown"


def app_header(section: Section) -> None:
    """Gradient band at the top of every page: app name + section."""
    with st.container(key="site_header"):
        st.html(
            f'<p class="ca-brand">{APP_NAME}<span class="ca-brand-dot"> &#9679;</span></p>'
            f'<p class="ca-section">{escape(SECTION_LABELS[section])}</p>'
        )


def start_page() -> None:
    """Called by the shell before each page runs."""
    st.session_state[_DISCLAIMER_SHOWN_KEY] = False


def chat_disclaimer(text: str = CHAT_DISCLAIMER) -> None:
    """The one-line disclaimer under a chat input. Replaces the footer box on chat pages.

    SMUD pages use the default; City chat pages pass CITY_CHAT_DISCLAIMER.
    """
    st.html(f'<p class="ca-chat-disclaimer">{escape(text)}</p>')
    st.session_state[_DISCLAIMER_SHOWN_KEY] = True


def page_footer() -> None:
    """Called by the shell after each page: the full disclaimer, unless a chat showed it."""
    if not st.session_state.get(_DISCLAIMER_SHOWN_KEY):
        disclaimer_footer()


def page_header(title: str, subtitle: str, icon: str, section: Section) -> None:
    """Compact title row: icon, title with the section's accent bar, one-line subtitle."""
    with st.container(key=f"page_header_{section}"):
        st.title(title, icon=icon, anchor=False)
        st.caption(subtitle)


def disclaimer_footer() -> None:
    """The three demo disclaimers (doc 02 section 9.3). Drawn after every page."""
    st.space("medium")
    with st.container(key="disclaimer"):
        for line in DISCLAIMER_LINES:
            st.markdown(f":material/info: {line}")


def estimate_note(text: str, label: str = "Estimate") -> None:
    """Small amber 'Estimate' / 'Preliminary' chip with a caption."""
    st.html(f'<span class="ca-chip ca-chip-estimate">{escape(label)}</span>')
    st.caption(text)


def safety_strip(link_page: str | None = None) -> None:
    """Red strip: what to do about a downed power line (doc 02 section 5)."""
    with st.container(key="safety_strip"):
        st.markdown(
            ":material/warning: **Power line down or sparking?** Stay at least 35 feet away "
            "and call **911**, then SMUD at 1-888-742-7683."
        )
        if link_page:
            st.page_link(link_page, label="Report an issue safely", icon=":material/arrow_forward:")


def setup_needed(missing: str = "OPENAI_API_KEY") -> None:
    """Shown when the OpenAI key is missing. Names the setting, never a value (CORE-02)."""
    with st.container(border=True):
        st.markdown(f":material/settings: **Setup needed:** the chat assistant needs `{missing}`.")
        st.caption(
            "Copy `.env.example` to `.env`, add your key, then restart the app. "
            "Tools that don't need the assistant still work."
        )


def coming_soon(title: str, text: str, link: str | None = None, key: str = "coming_soon") -> None:
    with st.container(border=True, key=key):
        st.markdown(f":material/schedule: **{title}**")
        st.write(text)
        if link:
            st.link_button("Official page", link, icon=":material/open_in_new:")


def data_vintage() -> None:
    st.caption(f"Data last updated: {_data_vintage()}")


def friendly_date(iso_date: str) -> str:
    """ "2026-11-27" -> "Nov 27, 2026". Anything that is not an ISO date is shown as-is."""
    try:
        day = date.fromisoformat(iso_date)
    except ValueError:
        return iso_date
    return f"{day:%b} {day.day}, {day.year}"


def data_freshness(last_updated: str) -> None:
    """City pages: "Data last refreshed: Nov 27, 2026" with a tooltip (doc 04 section 3.3).

    Pass the `last_updated` value of the data file the page answers from
    (seed_data.last_updated("city/waste_guide.json")).
    """
    shown = friendly_date(last_updated)
    st.caption(
        f":material/info: Data last refreshed: {shown}",
        help=DATA_FRESHNESS_HELP.format(date=shown),
    )
