"""City refresh tool, fetching (CITY-701). Offline: httpx is mocked, the network is disabled."""

import os
import shutil
import time
from datetime import date
from pathlib import Path

import httpx
import pytest

from scripts import refresh_city_data
from scripts.city_refresh import fetch
from scripts.city_refresh.fetch import Page

DATA = Path(__file__).resolve().parents[2] / "data"
CHART_URL = "https://www.cityofranchocordova.org/home/showpublisheddocument/1/2"
PAGE = Page(key="permit_chart", url=CHART_URL, file_name="do-i-need-a-permit")


def _client(handler, calls: list) -> httpx.Client:
    """An httpx client whose answers come from `handler`; every request is recorded."""

    def recording(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return handler(request)

    return httpx.Client(
        transport=httpx.MockTransport(recording),
        headers={"User-Agent": fetch.USER_AGENT},
    )


def _save(tmp_path, name: str, body: bytes = b"%PDF-1.4 sample") -> None:
    folder = tmp_path / "permits"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(body)


@pytest.fixture
def no_network(monkeypatch):
    """Any attempt to send an HTTP request fails the test."""

    def refuse(*args, **kwargs):
        raise AssertionError("a network request was made")

    monkeypatch.setattr(httpx.Client, "send", refuse)
    monkeypatch.setattr("socket.socket.connect", refuse)


@pytest.mark.parametrize("status", [403, 429])
def test_blocked_status_makes_one_request_and_uses_saved_copy(tmp_path, status):
    _save(tmp_path, "do-i-need-a-permit.pdf")
    calls: list = []
    client = _client(lambda request: httpx.Response(status), calls)

    result = fetch.get_page(PAGE, tmp_path, client, saved_only=False)

    assert len(calls) == 1  # no retry loop
    assert calls[0].headers["User-Agent"] == "RanchoCivicApp-Educational-Demo/1.0"
    assert result.origin == "saved"
    assert result.live_note == f"blocked (HTTP {status})"
    assert result.kind == "pdf"


def test_bot_check_page_counts_as_blocked(tmp_path):
    _save(tmp_path, "do-i-need-a-permit.pdf")
    calls: list = []
    page = b"<html><title>Access Denied</title>You don't have permission</html>"
    client = _client(lambda request: httpx.Response(200, content=page), calls)

    result = fetch.get_page(PAGE, tmp_path, client, saved_only=False)

    assert len(calls) == 1
    assert result.origin == "saved"
    assert result.live_note == "blocked (bot-check page)"


def test_live_page_is_used_when_the_site_answers(tmp_path):
    calls: list = []
    client = _client(lambda request: httpx.Response(200, content=b"%PDF-1.7 chart"), calls)

    result = fetch.get_page(PAGE, tmp_path, client, saved_only=False)

    assert result.origin == "live"
    assert result.kind == "pdf"
    assert result.content == b"%PDF-1.7 chart"


def test_network_error_falls_back_without_retry(tmp_path):
    _save(tmp_path, "do-i-need-a-permit.pdf")
    calls: list = []

    def fail(request):
        raise httpx.ConnectTimeout("too slow")

    result = fetch.get_page(PAGE, tmp_path, _client(fail, calls), saved_only=False)

    assert len(calls) == 1
    assert result.origin == "saved"
    assert result.live_note.startswith("error")


def test_lookalike_source_url_is_never_requested(tmp_path):
    calls: list = []
    client = _client(lambda request: httpx.Response(200, content=b"x"), calls)
    page = Page(key="permit_chart", url="https://www.cityofrc.us/permits", file_name="x")

    result = fetch.get_page(page, tmp_path, client, saved_only=False)

    assert calls == []
    assert result.origin == "missing"


def test_saved_only_makes_no_network_request(tmp_path, no_network):
    _save(tmp_path, "do-i-need-a-permit.pdf")

    results = fetch.get_pages([PAGE], tmp_path, saved_only=True)

    assert results["permit_chart"].origin == "saved"
    assert results["permit_chart"].live_note == "skipped (--saved-only)"


def test_pdf_is_preferred_over_html(tmp_path):
    _save(tmp_path, "do-i-need-a-permit.html", b"<html>saved</html>")
    _save(tmp_path, "do-i-need-a-permit.pdf")

    result = fetch.read_saved(PAGE, tmp_path, "skipped")

    assert result.saved_path.suffix == ".pdf"


def test_html_copy_is_used_when_no_pdf(tmp_path):
    _save(tmp_path, "do-i-need-a-permit.html", b"<html>saved</html>")

    result = fetch.read_saved(PAGE, tmp_path, "skipped")

    assert result.kind == "html"


def test_old_saved_copy_needs_resave(tmp_path):
    _save(tmp_path, "do-i-need-a-permit.pdf")
    path = tmp_path / "permits" / "do-i-need-a-permit.pdf"
    old = time.time() - 200 * 24 * 3600
    os.utime(path, (old, old))

    result = fetch.read_saved(PAGE, tmp_path, "skipped")

    assert result.needs_resave(date.today())
    assert not fetch.read_saved(PAGE, tmp_path / "none", "skipped").needs_resave(date.today())


def test_missing_page_is_listed_to_save_and_run_continues(tmp_path, no_network, capsys):
    repo = tmp_path / "repo"
    shutil.copytree(DATA / "city", repo / "data" / "city")
    _save(tmp_path, "forms-and-resources.pdf")  # a placeholder, not a readable PDF
    args = refresh_city_data.parse_args(
        ["--preview", "--saved-only", "--only", "permits", "--sources-dir", str(tmp_path)]
    )

    code = refresh_city_data.run(args, repo_root=repo)
    out = capsys.readouterr().out

    assert code == refresh_city_data.EXIT_PAGES_TO_SAVE
    assert "## Save this page\n- Open https://www.cityofranchocordova.org" in out
    assert "do-i-need-a-permit.pdf" in out
    assert "showpublisheddocument/18883" in out  # the chart URL comes from permits.json
    assert "forms_page: saved copy forms-and-resources.pdf" in out
    assert "forms_page: could not read the page" in out  # reported, the run went on
