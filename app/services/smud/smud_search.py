"""Live search of smud.org (SMUD-402, SMUD-501, source spec section 4.3, NFR-EXT-01..03).

SMUD's own search page loads its results from this endpoint:

    GET https://www.smud.org/api/sitecore/Search/PageFullAjax?search=...&page=1&categoryFilters=

It answers with an HTML fragment (not JSON). Each result looks like:

    <div class="hit">
      <div class="hit-title"><a href="/Going-Green/...">SMUD Charge@Home incentive</a></div>
      <div class="hit-description">Apply for your Charge at Home incentive with SMUD.</div>
      <div class="hit-url">...</div>
    </div>

Everything that comes back is untrusted text: the UI must escape titles and snippets.
Results are cached for one hour per query so we stay polite to smud.org (NFR-EXT-03).
This module is plain Python (no Streamlit), so tests can run it with a fake HTTP transport.
"""

import time
from urllib.parse import urlencode, urlparse

import httpx
from bs4 import BeautifulSoup

from app.models.smud_incentives import SearchHit
from app.utils.log import get_logger

logger = get_logger(__name__)

SEARCH_API = "https://www.smud.org/api/sitecore/Search/PageFullAjax"
SEARCH_PAGE = "https://www.smud.org/SearchResults"
SITE_ROOT = "https://www.smud.org"
USER_AGENT = "SMUD-Assistant-Educational-Demo/2.0"
TIMEOUT_SECONDS = 10.0
CACHE_SECONDS = 3600
MAX_HITS = 6

# Words that make SMUD's index return nothing when stacked ("ev charger rebate incentive").
FILLER_WORDS = ("rebates", "rebate", "incentives", "incentive", "any", "please")

# Tests replace this with httpx.MockTransport so no real network call is made.
_TRANSPORT: httpx.BaseTransport | None = None

# query key -> (time saved, hits). Only successful searches are cached.
_cache: dict[str, tuple[float, list[SearchHit]]] = {}


class SmudSearchError(Exception):
    """smud.org could not be reached or answered with an error. Show "Live results unavailable"."""


def clear_cache() -> None:
    _cache.clear()


def search_results_url(query: str) -> str:
    """Link to SMUD's full results page for this query (for "See all results on smud.org")."""
    params = {"search": query.strip(), "page": "1", "categoryFilters": ""}
    return f"{SEARCH_PAGE}?{urlencode(params)}"


def _absolute_url(href: str) -> str | None:
    """Turn a result link into a full https URL on smud.org.

    Anything else (other websites, javascript:, mailto:) is dropped: we only send people
    to SMUD's own pages, even if the search index ever returns an outside link.
    """
    href = href.strip()
    if href.startswith("/") and not href.startswith("//"):
        return SITE_ROOT + href
    host = urlparse(href).hostname or ""
    is_smud_host = host == "smud.org" or host.endswith(".smud.org")
    if href.startswith(("https://", "http://")) and is_smud_host:
        return "https://" + href.split("://", 1)[1]
    return None


# smud.org titles sometimes contain invisible zero-width characters; remove them.
_INVISIBLE = dict.fromkeys(map(ord, "​‌‍﻿"), None)


def _clean(text: str) -> str:
    """Remove invisible characters and collapse line breaks/indentation into single spaces."""
    return " ".join(text.translate(_INVISIBLE).split())


def parse_hits(html: str, max_hits: int = MAX_HITS) -> list[SearchHit]:
    """Read result rows from the PageFullAjax HTML fragment."""
    soup = BeautifulSoup(html, "html.parser")
    hits: list[SearchHit] = []
    seen_urls: set[str] = set()
    for block in soup.select(".hit"):
        link = block.select_one(".hit-title a")
        if link is None:
            continue
        title = _clean(link.get_text(" ", strip=True))
        url = _absolute_url(str(link.get("href", "")))
        if not title or not url or url in seen_urls:
            continue
        # The live site uses "hit-description"; older pages used "hit-desc".
        snippet_el = block.select_one(".hit-description") or block.select_one(".hit-desc")
        snippet = _clean(snippet_el.get_text(" ", strip=True)) if snippet_el else ""
        seen_urls.add(url)
        hits.append(SearchHit(title=title, url=url, snippet=snippet))
        if len(hits) >= max_hits:
            break
    return hits


def _fetch_html(query: str) -> str:
    """One GET to the smud.org search API. Raises SmudSearchError on any HTTP problem."""
    headers = {
        "User-Agent": USER_AGENT,
        # SMUD's page sends this header; without it the endpoint may return a full page.
        "X-Requested-With": "XMLHttpRequest",
        "Accept": "text/html",
    }
    params = {"search": query, "page": "1", "categoryFilters": ""}
    try:
        with httpx.Client(
            timeout=TIMEOUT_SECONDS,
            headers=headers,
            follow_redirects=True,
            transport=_TRANSPORT,
        ) as client:
            response = client.get(SEARCH_API, params=params)
            response.raise_for_status()
    except httpx.HTTPError as error:
        logger.warning("smud.org search failed: %s", type(error).__name__)
        raise SmudSearchError("smud.org search is unavailable right now") from error
    return response.text


def simplify_query(query: str) -> str:
    """Drop filler words like "rebate" and "incentive" that make the index return nothing."""
    words = [w for w in query.replace("?", " ").split() if w.lower() not in FILLER_WORDS]
    return " ".join(words)


def candidate_queries(query: str, fallback_queries: list[str] | None = None) -> list[str]:
    """The query first, then simpler versions, then the caller's fallbacks (no duplicates)."""
    candidates: list[str] = []
    for candidate in [query, simplify_query(query), *(fallback_queries or [])]:
        candidate = candidate.strip()
        if candidate and candidate.lower() not in {c.lower() for c in candidates}:
            candidates.append(candidate)
    return candidates


def search_smud(
    query: str, *, fallback_queries: list[str] | None = None, max_hits: int = MAX_HITS
) -> list[SearchHit]:
    """Search smud.org. Tries fallback queries when a search is empty.

    Returns [] when nothing matched; raises SmudSearchError when smud.org can't be reached.
    """
    query = query.strip()
    if not query:
        return []
    candidates = candidate_queries(query, fallback_queries)
    cache_key = "|".join(c.lower() for c in candidates) + f"|{max_hits}"
    cached = _cache.get(cache_key)
    if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
        return list(cached[1])

    hits: list[SearchHit] = []
    for candidate in candidates:
        hits = parse_hits(_fetch_html(candidate), max_hits=max_hits)
        if hits:
            break
    _cache[cache_key] = (time.monotonic(), hits)
    return list(hits)


# Characters that change how Markdown is drawn (links, bold, math with "$", HTML tags).
_MARKDOWN_SPECIAL = r"\`*_{}[]()<>#+-!|~$"


def escape_markdown(text: str) -> str:
    """Make untrusted smud.org text safe to show with st.markdown (it shows as plain text)."""
    return "".join(rf"\{ch}" if ch in _MARKDOWN_SPECIAL else ch for ch in text)
