"""City refresh tool, link check (CITY-704). httpx is mocked: no real link is ever requested."""

import json

import httpx

from scripts.city_refresh import links


def _client(answers: dict[tuple[str, str], int], calls: list) -> httpx.Client:
    """Answers by (method, url); anything not listed answers 200."""

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, str(request.url)))
        status = answers.get((request.method, str(request.url)), 200)
        return httpx.Response(status, content=b"<html>fine</html>")

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_collect_urls_finds_each_link_once(tmp_path):
    (tmp_path / "a.json").write_text(
        json.dumps({"x": {"url": "https://a.org/1"}, "list": [{"source_url": "https://a.org/1"}]}),
        encoding="utf-8",
    )
    (tmp_path / "b.json").write_text(
        json.dumps({"note": "not a link", "y": "http://b.org/2"}), encoding="utf-8"
    )

    assert links.collect_urls(tmp_path) == [
        ("https://a.org/1", "a.json: x.url"),
        ("http://b.org/2", "b.json: y"),
    ]


def test_ok_broken_and_head_refused():
    calls: list = []
    client = _client(
        {
            ("HEAD", "https://a.org/gone"): 404,
            ("GET", "https://a.org/gone"): 404,
            ("HEAD", "https://a.org/nohead"): 405,
        },
        calls,
    )
    pauses: list = []
    urls = [
        (u, "f.json: k") for u in ("https://a.org/ok", "https://a.org/gone", "https://a.org/nohead")
    ]

    results = links.check_links(urls, client, sleep=pauses.append)

    assert [r.status for r in results] == ["ok", "broken", "ok"]
    assert results[1].detail == "HTTP 404 (GET)"
    assert ("GET", "https://a.org/ok") not in calls  # HEAD was enough
    assert pauses and all(p == 1.0 for p in pauses)  # 1 s between requests
    assert len(pauses) == len(calls) - 1


def test_bot_block_is_blocked_not_broken_and_never_retried():
    calls: list = []
    client = _client({("HEAD", "https://city.org/a"): 403}, calls)

    [result] = links.check_links([("https://city.org/a", "f")], client, sleep=lambda s: None)

    assert result.status == "blocked"
    assert calls == [("HEAD", "https://city.org/a")]


def test_bot_check_page_on_get_is_blocked():
    def handler(request):
        if request.method == "HEAD":
            return httpx.Response(405)
        return httpx.Response(200, content=b"<title>Access Denied</title>")

    client = httpx.Client(transport=httpx.MockTransport(handler))

    [result] = links.check_links([("https://city.org/a", "f")], client, sleep=lambda s: None)

    assert result.status == "blocked"


def test_site_that_blocks_twice_is_not_asked_again():
    calls: list = []
    urls = [(f"https://city.org/{n}", "f") for n in range(5)] + [("https://other.org/x", "f")]
    client = _client({("HEAD", u): 403 for u, _ in urls[:5]}, calls)

    results = links.check_links(urls, client, sleep=lambda s: None)

    assert [r.status for r in results] == ["blocked"] * 5 + ["ok"]
    assert len([c for c in calls if "city.org" in c[1]]) == 2
    assert results[4].detail == "not requested: site blocks tools"


def test_connection_error_is_broken():
    def handler(request):
        raise httpx.ConnectError("no route")

    client = httpx.Client(transport=httpx.MockTransport(handler))

    [result] = links.check_links([("https://a.org/x", "f")], client, sleep=lambda s: None)

    assert result.status == "broken"
    assert "could not connect" in result.detail


def test_report_lines_split_broken_and_blocked():
    results = [
        links.LinkResult("https://a.org/1", "f", "ok"),
        links.LinkResult("https://a.org/2", "f", "broken", "HTTP 404 (GET)"),
        links.LinkResult("https://a.org/3", "f", "blocked", "HTTP 403 (HEAD)"),
    ]

    broken, blocked = links.report_lines(results)

    assert broken == ["- https://a.org/2 (f): HTTP 404 (GET)"]
    assert blocked == ["- https://a.org/3 (f): HTTP 403 (HEAD)"]
