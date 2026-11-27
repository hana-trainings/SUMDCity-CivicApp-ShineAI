"""Incentive live search chat (SMUD-501, source spec section 6.5). Plain Python.

Every message is a new search:
1. Build a smud.org query from the user's words (tuned phrase for known equipment).
2. Search smud.org (with fallback queries when the first one is empty).
3. Explain the hits in plain English. OpenAI may write it, but ONLY from the hits we pass
   (NFR-LLM-03); without a key, or if the call fails, we use a short template instead.
4. Empty or failed search -> a friendly message and SMUD's rebates page link.
"""

import json

from app.models.chat import ChatState, chips
from app.models.smud_incentives import SearchHit
from app.services import llm
from app.services.seed_data import load_json
from app.services.smud import incentive_intent as intent
from app.services.smud.incentives_chat import escape_dollars
from app.services.smud.smud_search import (
    SmudSearchError,
    escape_markdown,
    search_results_url,
    search_smud,
)

STARTER_CHIPS = chips(
    "EV charger rebates",
    "Heat pump water heater",
    "Appliance rebates",
    "Help paying my bill",
)

EXPLAIN_PROMPT = (
    "You explain smud.org search results to a SMUD customer in plain English. "
    "Use ONLY facts found in the titles and snippets in the JSON. Do not invent rebate "
    "amounts, dates, programs or eligibility. If the snippets give no details, say the "
    "pages below have them. Never promise approval. 2-4 short, friendly sentences, no links."
)


def start() -> ChatState:
    state = ChatState()
    state.add_assistant(
        "Hi! Tell me what you're looking for and I'll search smud.org and explain what I find. "
        "What would you like to search for?",
        choices=STARTER_CHIPS,
    )
    return state


def rebates_url() -> str:
    return load_json("smud/metadata.json")["urls"]["rebates_home"]


def respond(state: ChatState, text: str) -> None:
    query, fallbacks = intent.build_live_query(text)
    if not query:
        state.add_assistant("What should I search smud.org for? For example, \"EV charger\".")
        return

    block = {
        "type": "live_results",
        "id": len(state.messages),  # makes widget keys unique per results message
        "query": query,
        "hits": [],
        "status": "ok",
        "results_url": search_results_url(query),
        "rebates_url": rebates_url(),
    }
    try:
        hits = search_smud(query, fallback_queries=fallbacks)
    except SmudSearchError:
        block["status"] = "unavailable"
        state.add_assistant(
            "I couldn't reach smud.org just now. Please try again in a minute, "
            "or browse SMUD's rebates page below.",
            block=block,
        )
        return

    if not hits:
        block["status"] = "empty"
        state.add_assistant(
            f"I didn't find smud.org pages for \"{escape_markdown(query)}\". Try other words, "
            "or browse SMUD's rebates page below.",
            block=block,
        )
        return

    block["hits"] = [hit.model_dump() for hit in hits]
    state.add_assistant(explain_hits(query, hits), block=block)


def _template(query: str, hits: list[SearchHit]) -> str:
    plural = "page" if len(hits) == 1 else "pages"
    return (
        f"I found {len(hits)} smud.org {plural} for \"{escape_markdown(query)}\". "
        f"The top result is **{escape_markdown(hits[0].title)}**. "
        "Open a page below for the official details."
    )


def explain_hits(query: str, hits: list[SearchHit]) -> str:
    """Plain-English summary from the hits only. Falls back to a template."""
    template = _template(query, hits)
    if not llm.is_configured():
        return template
    payload = json.dumps(
        {"search": query, "hits": [{"title": h.title, "snippet": h.snippet} for h in hits]}
    )
    try:
        reply = llm.complete_text(EXPLAIN_PROMPT, payload, forbid_claims=True)
    except llm.LLMError:
        return template
    return escape_dollars(reply) if reply else template
