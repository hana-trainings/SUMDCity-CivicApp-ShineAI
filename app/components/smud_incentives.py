"""Result blocks for the Incentive Finder and Incentive live search (doc 02 section 5).

render_block(block) is passed to chat_panel. It draws:
- "incentive_results": program cards (best match first, 5 shown, the rest in "Show more")
  and smud.org result rows.
- "live_results": smud.org result rows and a "See all results on smud.org" link.

smud.org titles and snippets are untrusted: they go through escape_markdown / html.escape.
"""

from html import escape
from typing import Any

import streamlit as st

from app.components.layout import estimate_note
from app.services.smud.smud_search import escape_markdown

MAX_CARDS = 5
OPEN_ICON = ":material/open_in_new:"


def amount_label(low: float, high: float) -> str:
    """Amount chip text: $100–$600, $125, or "Free resource" when the amount is 0."""
    if not high:
        return "Free resource"
    if low == high:
        return f"${high:,.0f}"
    return f"${low:,.0f}–${high:,.0f}"


def eligibility_bullets(text: str, limit: int = 3) -> list[str]:
    """Split the eligibility sentence(s) into 2-3 short bullets."""
    sentences = [s.strip() for s in text.replace("\n", " ").split(". ") if s.strip()]
    return [s if s.endswith(".") else s + "." for s in sentences[:limit]]


def _md(text: str) -> str:
    """Seed text is trusted, but "$" would still turn into math in st.markdown."""
    return text.replace("$", r"\$")


def program_card(program: dict[str, Any], key_prefix: str) -> None:
    key = f"program-{key_prefix}-{program['program_id']}"
    with st.container(key=key):
        st.markdown(f"**{_md(program['name'])}**")
        amount = amount_label(program["incentive_min"], program["incentive_max"])
        st.html(
            f'<span class="ca-chip ca-chip-amount">{escape(amount)}</span> '
            '<span class="ca-chip ca-chip-estimate">Preliminary</span>'
        )
        for bullet in eligibility_bullets(program.get("eligibility", "")):
            st.markdown(f"- {_md(bullet)}")
        with st.expander("How to apply", key=f"{key}-apply"):
            steps = program.get("application_steps") or []
            if steps:
                st.markdown("\n".join(f"{i}. {_md(s)}" for i, s in enumerate(steps, 1)))
            docs = program.get("required_documents") or []
            if docs:
                st.markdown("**Documents:** " + _md(", ".join(docs)))
            if program.get("deadline"):
                st.markdown(f"**Deadline:** {_md(program['deadline'])}")
            if program.get("contractor_required"):
                st.markdown("**Contractor:** a participating contractor is required.")
            else:
                st.markdown("**Contractor:** not required.")
        st.link_button(
            "Official page", program["official_url"], icon=OPEN_ICON, key=f"{key}-link"
        )


def search_hit(hit: dict[str, str]) -> None:
    """Title link, one-line snippet, muted "smud.org" source label."""
    url = hit["url"].replace(" ", "%20").replace("(", "%28").replace(")", "%29")
    st.markdown(f"[{escape_markdown(hit['title'])}]({url})")
    snippet = hit.get("snippet", "")
    if len(snippet) > 160:
        snippet = snippet[:157].rstrip() + "..."
    caption = ":material/public: smud.org"
    if snippet:
        caption += " · " + escape_markdown(snippet)
    st.caption(caption)


def _programs_section(block: dict[str, Any]) -> None:
    programs = block.get("programs") or []
    if not programs:
        return
    st.markdown("**Programs that may fit**")
    prefix = str(block.get("id", 0))
    for program in programs[:MAX_CARDS]:
        program_card(program, prefix)
    if len(programs) > MAX_CARDS:
        with st.expander(f"Show more ({len(programs) - MAX_CARDS})", key=f"more-{prefix}"):
            for program in programs[MAX_CARDS:]:
                program_card(program, prefix)
    estimate_note(block.get("disclaimer", ""), label="Preliminary")


def _hits_section(block: dict[str, Any], heading: str) -> None:
    hits = block.get("hits") or []
    status = block.get("live_status") or block.get("status")
    st.markdown(f"**{heading}**")
    if status == "unavailable":
        st.caption("Live results unavailable right now.")
    elif not hits:
        st.caption("No smud.org pages matched.")
    for hit in hits:
        search_hit(hit)
    key = f"links-{block.get('type')}-{block.get('id', 0)}"
    if hits and block.get("results_url"):
        st.link_button(
            "See all results on smud.org", block["results_url"], icon=OPEN_ICON, key=key
        )
    elif block.get("rebates_url"):
        st.link_button("SMUD rebates page", block["rebates_url"], icon=OPEN_ICON, key=key)


def render_block(block: dict[str, Any]) -> None:
    if block.get("type") == "incentive_results":
        _programs_section(block)
        _hits_section(block, "From smud.org")
    elif block.get("type") == "live_results":
        _hits_section(block, "Results from smud.org")
