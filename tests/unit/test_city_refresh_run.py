"""City refresh tool, whole runs (CITY-703, CITY-704): preview, write, block, refuse, report.

Each test builds a throwaway git repo in tmp_path with copies of the City data files, so the real
data/ folder is never touched. Page parsing is replaced by small hand-written values, so no City
PDF is needed, and --saved-only means no network request is made.
"""

import json
import shutil
import subprocess
from datetime import date
from pathlib import Path

import httpx
import pytest

from scripts import refresh_city_data as tool
from scripts.city_refresh import parse_permits
from scripts.city_refresh.parse_permits import FormLink

REAL_DATA = Path(__file__).resolve().parents[2] / "data"
TODAY = date(2027, 1, 15)
CHART_ROWS = [
    ["PROJECT TYPE", "PERMIT REQUIRED?"],
    ["ADU\ufffds (Accessory Dwelling Units)", "YES"],
    ["AIR CONDITIONER AND\nHEATING, INCLUDING FURNACE\nREPLACEMENT (New or replacement)", "YES"],
    ["FENCES", "NO, if under 7\ufffd high"],
    ["PATIO COVER, SHADE STRUCTURES,\nTRELLIS, SHEDS", "NO, if they do not exceed 120 SF"],
    ["RE-ROOF", "YES"],
    ["ROOF REPAIRS", "NO, less than 10%, or\n1,000 SF whichever\nis less"],
    ["SOLAR PANELS", "YES"],
    ["WATER HEATER", "YES"],
    ["CARPORT", "YES"],
]


def _git(repo: Path, *args: str) -> None:
    subprocess.run(  # noqa: S603 - fixed git command in a temp folder
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],  # noqa: S607
        cwd=repo,
        check=True,
        capture_output=True,
    )


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A small git repo with the City data files, saved pages and fake page parsing."""
    root = tmp_path / "repo"
    (root / "data" / "city").mkdir(parents=True)
    for name in ("permits.json", "city_contacts.json"):
        shutil.copy(REAL_DATA / "city" / name, root / "data" / "city" / name)
    shutil.copy(REAL_DATA / "README.md", root / "data" / "README.md")
    _git(root, "init", "-q")
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "start")

    sources = tmp_path / "sources" / "permits"
    sources.mkdir(parents=True)
    for name in ("do-i-need-a-permit", "forms-and-resources", "building-and-safety", "contact-us"):
        (sources / f"{name}.pdf").write_bytes(b"%PDF-1.4 hand-written placeholder")

    permits = json.loads((root / "data" / "city" / "permits.json").read_text("utf-8"))
    forms = [FormLink(f["name"], f["url"]) for p in permits["projects"] for f in p["forms"]]
    state = {"rows": [list(row) for row in CHART_ROWS], "forms": forms}
    monkeypatch.setattr(parse_permits, "chart_rows_from_pdf", lambda content: state["rows"])
    monkeypatch.setattr(parse_permits, "form_links", lambda content, kind: state["forms"])
    monkeypatch.setattr(
        parse_permits, "link_for_label", lambda c, k, label: permits["shared"]["apply_url"]
    )
    state["root"] = root
    state["sources"] = tmp_path / "sources"
    return state


def _run(repo, *flags: str, tests_ok: bool = True) -> int:
    args = tool.parse_args(
        ["--saved-only", "--only", "permits", "--sources-dir", str(repo["sources"]), *flags]
    )
    return tool.run(
        args, repo_root=repo["root"], run_tests=lambda root: (tests_ok, "9 passed"), today=TODAY
    )


def _set_row(repo, label: str, answer: str) -> None:
    for row in repo["rows"]:
        if row[0] == label:
            row[1] = answer


def _snapshot(repo) -> dict[str, bytes]:
    data = repo["root"] / "data"
    return {str(p): p.read_bytes() for p in data.rglob("*") if p.is_file()}


def test_nothing_changed_exits_0_and_writes_nothing(repo):
    before = _snapshot(repo)

    assert _run(repo) == tool.EXIT_DONE
    assert _snapshot(repo) == before


def test_preview_leaves_every_file_byte_for_byte_unchanged(repo, capsys):
    _set_row(repo, "FENCES", "NO, if under 8\ufffd high")
    before = _snapshot(repo)

    code = _run(repo, "--preview")

    assert code == tool.EXIT_PREVIEW_CHANGES
    assert _snapshot(repo) == before
    assert "`projects[fence].exempt_when`" in capsys.readouterr().out


def test_default_run_writes_only_the_changed_field(repo):
    _set_row(repo, "FENCES", "NO, if under 8\ufffd high")
    path = repo["root"] / "data" / "city" / "permits.json"
    before = path.read_text("utf-8").splitlines()

    assert _run(repo) == tool.EXIT_DONE

    after = path.read_text("utf-8").splitlines()
    changed = [(old, new) for old, new in zip(before, after, strict=True) if old != new]
    assert len(changed) == 3  # last_updated, the fence's exempt_when and its verified_on
    assert '"last_updated": "2027-01-15"' in changed[0][1]
    assert '"exempt_when": "No permit if under 8 feet high."' in changed[1][1]
    assert '"verified_on": "2027-01-15"' in changed[2][1]
    readme = (repo["root"] / "data" / "README.md").read_text("utf-8")
    assert (
        "| 2027-01-15 | `city/permits.json` | Refresh tool (doc 06): projects[fence].exempt_when"
        in readme
    )


def test_yes_to_no_is_blocked_with_exit_2_and_not_written(repo, capsys):
    _set_row(repo, "WATER HEATER", "NO")
    before = _snapshot(repo)

    assert _run(repo) == tool.EXIT_BLOCKED
    assert _snapshot(repo) == before
    out = capsys.readouterr().out
    assert "## Blocked changes (not written)\n- `projects[water_heater].permit_required`" in out
    assert "0 changed, 1 blocked, 0 pages to save" in out


def test_refuses_to_write_with_uncommitted_changes(repo, capsys):
    path = repo["root"] / "data" / "city" / "permits.json"
    path.write_text(path.read_text("utf-8") + " ", encoding="utf-8")
    _set_row(repo, "FENCES", "NO, if under 8\ufffd high")
    before = _snapshot(repo)

    assert _run(repo) == tool.EXIT_REFUSED
    assert _snapshot(repo) == before
    assert "uncommitted changes" in capsys.readouterr().out


def test_preview_is_allowed_with_uncommitted_changes(repo):
    path = repo["root"] / "data" / "city" / "permits.json"
    path.write_text(path.read_text("utf-8") + " ", encoding="utf-8")

    assert _run(repo, "--preview") == tool.EXIT_DONE


def test_failed_tests_after_writing_exit_2(repo, capsys):
    _set_row(repo, "FENCES", "NO, if under 8\ufffd high")

    assert _run(repo, tests_ok=False) == tool.EXIT_BLOCKED
    assert "FAILED" in capsys.readouterr().out


def test_report_is_saved_with_every_section(repo):
    _set_row(repo, "FENCES", "NO, if under 8\ufffd high")
    _set_row(repo, "WATER HEATER", "NO")

    _run(repo, "--preview")

    report = (repo["root"] / "scripts" / "output" / "city-refresh-20270115.md").read_text("utf-8")
    for heading in (
        "## Sources",
        "## Save this page",
        "## Re-save this page",
        "## Changes",
        "## Blocked changes",
        "## Not found",
        "## New on City site",
    ):
        assert heading in report
    assert "- permit_chart: saved copy do-i-need-a-permit.pdf" in report
    assert "- CARPORT" in report  # on the chart, not in the file: reported, never created
    assert report.rstrip().endswith("1 changed, 1 blocked, 0 pages to save")


def test_missing_page_exits_3_and_other_pages_still_run(repo, capsys):
    (repo["sources"] / "permits" / "do-i-need-a-permit.pdf").unlink()
    index = next(i for i, f in enumerate(repo["forms"]) if f.name.startswith("Plumbing PME"))
    old = repo["forms"][index]
    repo["forms"][index] = FormLink(old.name, old.url[:-1] + "9")  # same document, new version

    code = _run(repo, "--preview")

    out = capsys.readouterr().out
    assert code == tool.EXIT_PAGES_TO_SAVE
    assert "Save as PDF, save as" in out and "do-i-need-a-permit.pdf" in out
    assert "document updated (new version)" in out  # the forms page was still read


# ---------------------------------------------------------------- contacts and links (CITY-704)

BUILDING_TEXT = (
    "Building and Safety\nIf you have questions, contact the Building and Safety Division\n"
    "at PermitServices@cityofranchocordova.org or 916.851.8799.\n"
    "City Hall is located at 2729 Prospect Park Drive."
)


def test_contacts_run_writes_the_new_phone(repo, monkeypatch):
    monkeypatch.setattr(parse_permits, "page_text", lambda content, kind: BUILDING_TEXT)
    args = tool.parse_args(
        ["--saved-only", "--only", "contacts", "--sources-dir", str(repo["sources"])]
    )

    code = tool.run(args, repo_root=repo["root"], run_tests=lambda root: (True, "ok"), today=TODAY)

    contacts = json.loads(
        (repo["root"] / "data" / "city" / "city_contacts.json").read_text("utf-8")
    )
    permit_services = contacts["contacts"]["permit_services"]
    assert code == tool.EXIT_DONE
    assert permit_services["phone"] == "916-851-8799"
    assert permit_services["email"] == "PermitServices@cityofranchocordova.org"
    assert permit_services["verified_on"] == "2027-01-15"
    assert contacts["contacts"]["city_hall"]["verified_on"] == "2026-11-27"  # untouched
    readme = (repo["root"] / "data" / "README.md").read_text("utf-8")
    assert (
        "`city/city_contacts.json` | Refresh tool (doc 06): contacts.permit_services.phone"
        in readme
    )


def test_link_check_reports_and_changes_nothing(repo, monkeypatch, capsys):
    monkeypatch.setattr("time.sleep", lambda seconds: None)

    def handler(request):
        if "atlasdisposal" in str(request.url):
            return httpx.Response(404)
        if "cityofranchocordova" in str(request.url):
            return httpx.Response(403)
        return httpx.Response(200)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    args = tool.parse_args(["--preview", "--only", "links", "--sources-dir", str(repo["sources"])])
    before = _snapshot(repo)

    code = tool.run(args, repo_root=repo["root"], client=client, today=TODAY)

    out = capsys.readouterr().out
    assert code == tool.EXIT_DONE
    assert _snapshot(repo) == before
    assert "## Broken links\n- https://atlasdisposal.com/" in out
    assert "## Blocked links, check by hand" in out
    assert out.count("(HEAD)") >= 2  # the City site was asked twice, then left alone
    assert "not requested: site blocks tools" in out


def test_link_check_is_skipped_with_saved_only(repo, capsys):
    args = tool.parse_args(
        ["--preview", "--saved-only", "--only", "links", "--sources-dir", str(repo["sources"])]
    )

    assert tool.run(args, repo_root=repo["root"], today=TODAY) == tool.EXIT_DONE
    assert "skipped: --saved-only makes no network requests" in capsys.readouterr().out
