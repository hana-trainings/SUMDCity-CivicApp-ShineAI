"""smud.org live search (SMUD-402, SMUD-501, NFR-EXT-01..03). Offline: HTTP is faked."""

import httpx
import pytest

from app.services.smud import smud_search
from app.services.smud.smud_search import (
    SmudSearchError,
    candidate_queries,
    escape_markdown,
    parse_hits,
    search_results_url,
    search_smud,
)

# Shaped like the real PageFullAjax answer (an HTML fragment, checked against smud.org).
SAMPLE_HTML = """
<form data-ajax-action="/api/sitecore/Search/PageFullAjax">
  <p>Search results for <mark>"charge@home"</mark> returned the following results </p>
  <div class="search-results"><div class="hits">
    <div class="hit">
      <div class="hit-title"><a
        href="/Going-Green/Electric-Vehicles/Charge-at-Home-application-page" target="_blank"
        >SMUD Charge@Home incentive</a></div>
      <div class="hit-description">Apply for your Charge at Home incentive with SMUD.</div>
      <div class="hit-url"><a href="/Going-Green/Electric-Vehicles/Charge-at-Home-application-page">
        https://www.smud.org/Going-Green/Electric-Vehicles/Charge-at-Home-application-page</a></div>
    </div>
    <div class="hit">
      <div class="hit-title"><a href="/Going-Green/Electric-Vehicles/Residential">Residential
        electric vehicles</a></div>
      <div class="hit-description"></div>
    </div>
    <div class="hit">
      <div class="hit-title"><a href="javascript:alert(1)">Bad link</a></div>
    </div>
    <div class="hit">
      <div class="hit-title"><a href="/Going-Green/Electric-Vehicles/Residential"
        >Duplicate</a></div>
    </div>
  </div></div>
  <nav data-search-pagination id="search_pagination"></nav>
</form>
"""
EMPTY_HTML = '<form><div class="search-results"><div class="hits"></div></div></form>'


@pytest.fixture(autouse=True)
def fresh_cache():
    smud_search.clear_cache()
    yield
    smud_search.clear_cache()


def fake_site(monkeypatch, handler) -> list[httpx.Request]:
    """Route smud.org calls to `handler(request) -> httpx.Response`; returns the requests seen."""
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    monkeypatch.setattr(smud_search, "_TRANSPORT", httpx.MockTransport(record))
    return seen


def test_parse_hits_reads_title_url_and_snippet():
    hits = parse_hits(SAMPLE_HTML)
    titles = [h.title for h in hits]
    assert titles == ["SMUD Charge@Home incentive", "Residential electric vehicles"]
    assert hits[0].url == (
        "https://www.smud.org/Going-Green/Electric-Vehicles/Charge-at-Home-application-page"
    )
    assert hits[0].snippet == "Apply for your Charge at Home incentive with SMUD."
    assert hits[1].snippet == ""


def test_parse_hits_drops_unsafe_and_duplicate_links():
    urls = [h.url for h in parse_hits(SAMPLE_HTML)]
    assert all(u.startswith("https://www.smud.org/") for u in urls)
    assert len(urls) == len(set(urls))


def test_parse_hits_respects_max_hits():
    assert len(parse_hits(SAMPLE_HTML, max_hits=1)) == 1


def test_search_sends_agreed_user_agent_and_params(monkeypatch):
    seen = fake_site(monkeypatch, lambda request: httpx.Response(200, text=SAMPLE_HTML))
    hits = search_smud("Charge@Home")
    assert hits[0].title == "SMUD Charge@Home incentive"
    request = seen[0]
    assert request.headers["User-Agent"] == "SMUD-Assistant-Educational-Demo/2.0"
    assert request.url.path == "/api/sitecore/Search/PageFullAjax"
    assert request.url.params["search"] == "Charge@Home"
    assert request.url.params["page"] == "1"
    assert request.url.params["categoryFilters"] == ""
    assert smud_search.TIMEOUT_SECONDS == 10


def test_search_tries_fallback_queries_when_empty(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        found = request.url.params["search"] == "home rebates"
        return httpx.Response(200, text=SAMPLE_HTML if found else EMPTY_HTML)

    seen = fake_site(monkeypatch, handler)
    hits = search_smud("ev charger rebate incentive", fallback_queries=["home rebates"])
    assert hits
    searched = [r.url.params["search"] for r in seen]
    assert searched == ["ev charger rebate incentive", "ev charger", "home rebates"]


def test_search_returns_empty_list_when_nothing_matches(monkeypatch):
    fake_site(monkeypatch, lambda request: httpx.Response(200, text=EMPTY_HTML))
    assert search_smud("zzz nothing") == []


def test_search_raises_clear_error_when_site_is_down(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    fake_site(monkeypatch, handler)
    with pytest.raises(SmudSearchError, match="unavailable"):
        search_smud("Charge@Home")


def test_search_raises_on_server_error(monkeypatch):
    fake_site(monkeypatch, lambda request: httpx.Response(503, text="busy"))
    with pytest.raises(SmudSearchError):
        search_smud("Charge@Home")


def test_results_are_cached_for_an_hour(monkeypatch):
    seen = fake_site(monkeypatch, lambda request: httpx.Response(200, text=SAMPLE_HTML))
    search_smud("Charge@Home")
    search_smud("charge@home")
    assert len(seen) == 1


def test_blank_query_makes_no_request(monkeypatch):
    seen = fake_site(monkeypatch, lambda request: httpx.Response(200, text=SAMPLE_HTML))
    assert search_smud("   ") == []
    assert seen == []


def test_candidate_queries_strip_filler_words_without_duplicates():
    queries = candidate_queries("heat pump rebate?", ["heat pump"])
    assert queries == ["heat pump rebate?", "heat pump"]


def test_search_results_url_links_to_full_results_page():
    url = search_results_url("heat pump rebate")
    assert url.startswith("https://www.smud.org/SearchResults?")
    assert "search=heat+pump+rebate" in url


def test_escape_markdown_neutralises_links_and_math():
    assert escape_markdown("[x](javascript:1) $5") == r"\[x\]\(javascript:1\) \$5"
