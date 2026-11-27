"""Incentive live search chat (SMUD-501). Offline: smud.org search is faked."""

import pytest

from app.models.smud_incentives import SearchHit
from app.services import llm
from app.services.smud import incentives_live_chat as live
from app.services.smud.smud_search import SmudSearchError

HITS = [
    SearchHit(
        title="Rebates for my home",
        url="https://www.smud.org/Rebates-and-Savings-Tips/Rebates-for-My-Home",
        snippet="Find rebates for energy-efficient upgrades.",
    ),
    SearchHit(title="Appliance [rebates]", url="https://www.smud.org/appliances", snippet=""),
]


def run(monkeypatch, text, result):
    """Send one message with search_smud returning `result` (a list, or an exception)."""
    searched: list[tuple[str, list[str]]] = []

    def fake(query, *, fallback_queries=None, max_hits=6):
        searched.append((query, fallback_queries or []))
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(live, "search_smud", fake)
    state = live.start()
    state.add_user(text)
    live.respond(state, text)
    return state, searched


def test_greeting_has_suggestion_chips():
    assert live.start().messages[0].choices


def test_hits_are_explained_and_listed(monkeypatch):
    state, searched = run(monkeypatch, "appliance rebates", HITS)
    message = state.messages[-1]
    assert searched[0][0] == "appliance rebates"
    assert "I found 2 smud.org pages" in message.content
    assert message.block["type"] == "live_results"
    assert message.block["hits"][0]["url"].startswith("https://www.smud.org/")
    assert "SearchResults" in message.block["results_url"]


def test_users_own_words_are_searched_with_fallbacks(monkeypatch):
    _, searched = run(monkeypatch, "help paying my bill", HITS)
    query, fallbacks = searched[0]
    assert query == "help paying my bill"
    assert "rebates for my home" in fallbacks


def test_hit_titles_are_escaped_in_the_template(monkeypatch):
    state, _ = run(monkeypatch, "appliances", list(reversed(HITS)))
    assert r"Appliance \[rebates\]" in state.messages[-1].content


@pytest.mark.parametrize(
    ("result", "status"), [([], "empty"), (SmudSearchError("down"), "unavailable")]
)
def test_empty_or_failed_search_is_graceful(monkeypatch, result, status):
    state, _ = run(monkeypatch, "heat pump", result)
    message = state.messages[-1]
    assert message.block["status"] == status
    assert message.block["hits"] == []
    assert message.block["rebates_url"] == live.rebates_url()
    assert "rebates page" in message.content


def test_blank_question_asks_what_to_search(monkeypatch):
    state, searched = run(monkeypatch, "?!", HITS)
    assert searched == []
    assert state.messages[-1].content.endswith("\".")


def test_llm_explains_from_hits_only(monkeypatch, fake_llm):
    fake_llm.replies.append("SMUD lists rebates for home upgrades. See the pages below.")
    state, _ = run(monkeypatch, "appliance rebates", HITS)
    assert state.messages[-1].content.startswith("SMUD lists rebates")
    sent = fake_llm.calls[0][1]["content"]
    assert "Rebates for my home" in sent
    assert "ONLY" in fake_llm.calls[0][0]["content"]


def test_llm_failure_falls_back_to_listing_hits(monkeypatch, fake_llm):
    fake_llm.replies.append(llm.LLMError("boom"))
    state, _ = run(monkeypatch, "appliance rebates", HITS)
    assert "I found 2 smud.org pages" in state.messages[-1].content
