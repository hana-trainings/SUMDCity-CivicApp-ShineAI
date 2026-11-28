"""Check every link in data/city/*.json (CITY-704). Nothing is ever changed because of a link.

- HEAD first (cheap); GET only when HEAD did not give a clear answer. 1 second between requests.
- A 403 / 429 / bot-check page means the site blocks automated tools: "blocked, check by hand",
  not "broken". Like the page fetch, we never retry or work around a block.
- After two blocks from the same website we stop asking it: the rest of its links are listed as
  blocked without a request (one polite request per page, doc 06 §2).
"""

import json
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

from scripts.city_refresh.fetch import looks_like_bot_check

PAUSE_SECONDS = 1.0
BLOCKS_BEFORE_SKIPPING_HOST = 2
BLOCK_STATUSES = {403, 429}


@dataclass
class LinkResult:
    url: str
    where: str  # first place it is used, e.g. "permits.json: shared.apply_url"
    status: str  # "ok", "broken" or "blocked"
    detail: str = ""


def _walk(node: Any, path: str) -> Iterator[tuple[str, str]]:
    """(path, value) for every text value in a JSON tree."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _walk(value, f"{path}.{key}" if path else key)
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from _walk(value, f"{path}[{index}]")
    elif isinstance(node, str):
        yield path, node


def collect_urls(data_dir: Path) -> list[tuple[str, str]]:
    """Each different http(s) URL in data_dir/*.json once, with the first place it is used."""
    seen: dict[str, str] = {}
    for path in sorted(data_dir.glob("*.json")):
        data = json.loads(path.read_text("utf-8"))
        for where, value in _walk(data, ""):
            if value.startswith(("https://", "http://")) and value not in seen:
                seen[value] = f"{path.name}: {where}"
    return list(seen.items())


def _answer(response: httpx.Response) -> str:
    """'ok', 'blocked' or 'broken' for one response."""
    if response.status_code in BLOCK_STATUSES:
        return "blocked"
    if response.status_code < 400:
        if response.request.method == "GET" and looks_like_bot_check(response.content):
            return "blocked"
        return "ok"
    return "broken"


def check_url(
    url: str, where: str, client: httpx.Client, sleep: Callable[[float], None]
) -> LinkResult:
    """HEAD, then GET only if HEAD was not clearly ok or blocked."""
    try:
        head = client.head(url)
        verdict = _answer(head)
        if verdict != "broken":
            return LinkResult(url, where, verdict, f"HTTP {head.status_code} (HEAD)")
        # Some servers refuse HEAD (405) or answer it wrongly; ask once more with GET.
        sleep(PAUSE_SECONDS)
        get = client.get(url)
        return LinkResult(url, where, _answer(get), f"HTTP {get.status_code} (GET)")
    except httpx.HTTPError as error:
        return LinkResult(url, where, "broken", f"could not connect ({type(error).__name__})")


def check_links(
    urls: list[tuple[str, str]],
    client: httpx.Client,
    sleep: Callable[[float], None] | None = None,
) -> list[LinkResult]:
    """Check each (url, where), politely. Returns one result per URL."""
    sleep = sleep or time.sleep
    results: list[LinkResult] = []
    blocks_per_host: dict[str, int] = {}
    for index, (url, where) in enumerate(urls):
        host = urlparse(url).hostname or ""
        if blocks_per_host.get(host, 0) >= BLOCKS_BEFORE_SKIPPING_HOST:
            results.append(LinkResult(url, where, "blocked", "not requested: site blocks tools"))
            continue
        if index:
            sleep(PAUSE_SECONDS)
        result = check_url(url, where, client, sleep)
        if result.status == "blocked":
            blocks_per_host[host] = blocks_per_host.get(host, 0) + 1
        results.append(result)
    return results


def report_lines(results: list[LinkResult]) -> tuple[list[str], list[str]]:
    """(broken lines, blocked lines) for the report."""
    broken = [f"- {r.url} ({r.where}): {r.detail}" for r in results if r.status == "broken"]
    blocked = [f"- {r.url} ({r.where}): {r.detail}" for r in results if r.status == "blocked"]
    return broken, blocked
