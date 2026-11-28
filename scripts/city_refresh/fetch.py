"""Get each City page: one polite live request, or the browser-saved copy (CITY-701).

The City website blocks automated tools with HTTP 403 (bot protection); we respect that (doc 06 §2):
- one request per page, with an honest User-Agent, and no retries;
- a 403, a 429 or a bot-check page means "blocked": we stop trying that page;
- no fake browser, no headless browser, no proxies, no copied cookies.
When a page is blocked we read the saved copy from scripts/city_sources/permits/ instead.
"""

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse

import httpx

USER_AGENT = "RanchoCivicApp-Educational-Demo/1.0"
TIMEOUT_SECONDS = 20
CITY_HOSTS = {"cityofranchocordova.org", "www.cityofranchocordova.org"}

# Saved copies older than this are flagged "Re-save this page" (B9).
MAX_SAVED_AGE_DAYS = 120

# Words that show up on bot-check or "Access Denied" pages instead of the real content.
BOT_CHECK_MARKERS = (
    "access denied",
    "captcha",
    "are you a robot",
    "verify you are human",
    "checking your browser",
    "just a moment",
    "request unsuccessful",
)

# The key in permits.json -> "sources" and the saved file name (without extension) for each page.
# The URLs themselves live in the JSON, not here (doc 06 §4).
SAVED_FILE_NAMES = {
    "permit_chart": "do-i-need-a-permit",
    "forms_page": "forms-and-resources",
    "building_and_safety": "building-and-safety",
    "contact_us": "contact-us",
    "faq": "faq",
}


@dataclass
class Page:
    """One City page the tool reads."""

    key: str  # e.g. "permit_chart" (key in permits.json -> sources)
    url: str
    file_name: str  # saved file name without extension, e.g. "do-i-need-a-permit"


@dataclass
class FetchResult:
    """What we got for one page and where it came from."""

    page: Page
    origin: str  # "live", "saved" or "missing"
    live_note: str  # e.g. "blocked (HTTP 403)" or "skipped (--saved-only)"
    content: bytes | None = None
    kind: str = ""  # "pdf" or "html"
    saved_path: Path | None = None
    saved_on: date | None = None

    def needs_resave(self, today: date) -> bool:
        """True when the saved copy is older than MAX_SAVED_AGE_DAYS (B9)."""
        if self.origin != "saved" or self.saved_on is None:
            return False
        return (today - self.saved_on).days > MAX_SAVED_AGE_DAYS


def is_city_url(url: str) -> bool:
    """True only for https links on the City's own website (lookalike sites are refused)."""
    parsed = urlparse(url)
    return parsed.scheme == "https" and (parsed.hostname or "") in CITY_HOSTS


def looks_like_bot_check(body: bytes) -> bool:
    """True when an HTML answer is a bot-check / Access Denied page, not the real page."""
    text = body[:20000].decode("utf-8", errors="replace").lower()
    return any(marker in text for marker in BOT_CHECK_MARKERS)


def content_kind(body: bytes, content_type: str = "") -> str:
    """'pdf' when the bytes are a PDF, otherwise 'html'."""
    if body.startswith(b"%PDF") or "pdf" in content_type.lower():
        return "pdf"
    return "html"


def fetch_live(url: str, client: httpx.Client) -> tuple[bytes | None, str]:
    """Make ONE polite GET request. Returns (body, note); body is None when blocked or failed.

    There is deliberately no retry: a block means the site does not want automated visitors.
    """
    if not is_city_url(url):
        return None, "not requested (not a cityofranchocordova.org https link)"
    try:
        response = client.get(url)
    except httpx.HTTPError as error:
        return None, f"error ({type(error).__name__})"
    if response.status_code in (403, 429):
        return None, f"blocked (HTTP {response.status_code})"
    if response.status_code != 200:
        return None, f"error (HTTP {response.status_code})"
    body = response.content
    kind = content_kind(body, response.headers.get("content-type", ""))
    if kind == "html" and looks_like_bot_check(body):
        return None, "blocked (bot-check page)"
    return body, "ok"


def find_saved_file(sources_dir: Path, file_name: str) -> Path | None:
    """The saved copy for a page: the .pdf if it exists, else the .html (doc 06 §2)."""
    folder = sources_dir / "permits"
    for extension in (".pdf", ".html"):
        candidate = folder / f"{file_name}{extension}"
        if candidate.is_file():
            return candidate
    return None


def read_saved(page: Page, sources_dir: Path, live_note: str) -> FetchResult:
    """Read the saved copy of a page, or report it as missing."""
    path = find_saved_file(sources_dir, page.file_name)
    if path is None:
        return FetchResult(page=page, origin="missing", live_note=live_note)
    body = path.read_bytes()
    # The file's modified time is the day the trainer saved it from the browser.
    saved_on = datetime.fromtimestamp(path.stat().st_mtime).date()
    return FetchResult(
        page=page,
        origin="saved",
        live_note=live_note,
        content=body,
        kind=content_kind(body),
        saved_path=path,
        saved_on=saved_on,
    )


def get_page(
    page: Page, sources_dir: Path, client: httpx.Client | None, saved_only: bool
) -> FetchResult:
    """Try live first (unless saved_only), then the saved copy (B2)."""
    if saved_only or client is None:
        return read_saved(page, sources_dir, "skipped (--saved-only)")
    body, note = fetch_live(page.url, client)
    if body is not None:
        return FetchResult(
            page=page, origin="live", live_note=note, content=body, kind=content_kind(body)
        )
    return read_saved(page, sources_dir, note)


def make_client() -> httpx.Client:
    """The one HTTP client the tool uses: honest User-Agent, 20 s timeout."""
    return httpx.Client(
        headers={"User-Agent": USER_AGENT},
        timeout=TIMEOUT_SECONDS,
        follow_redirects=True,
    )


def pages_from_sources(sources: dict[str, str], keys: list[str]) -> list[Page]:
    """Build Page objects from permits.json -> sources for the given keys (unknown keys skipped)."""
    pages = []
    for key in keys:
        if key in sources and key in SAVED_FILE_NAMES:
            pages.append(Page(key=key, url=sources[key], file_name=SAVED_FILE_NAMES[key]))
    return pages


def get_pages(
    pages: list[Page],
    sources_dir: Path,
    saved_only: bool,
    client: httpx.Client | None = None,
) -> dict[str, FetchResult]:
    """Get every page once. Creates (and closes) its own client unless one is passed in.

    With saved_only no client is ever created, so no network request can happen (AC2).
    """
    own_client = client is None and not saved_only
    if own_client:
        client = make_client()
    try:
        return {page.key: get_page(page, sources_dir, client, saved_only) for page in pages}
    finally:
        if own_client and client is not None:
            client.close()
