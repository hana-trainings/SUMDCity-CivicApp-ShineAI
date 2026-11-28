"""Refresh City permit data from the City website or browser-saved copies (doc 06).

Usage (from the repo root, virtual environment on):
    python scripts/refresh_city_data.py                 # refresh and write validated changes
    python scripts/refresh_city_data.py --preview       # same, but write nothing
    python scripts/refresh_city_data.py --saved-only    # no live requests; saved pages only
    python scripts/refresh_city_data.py --only permits  # permits | contacts | links

Exit codes (doc 06 B10): 0 done, 1 preview found changes, 2 a change was blocked,
3 pages to save and no saved copy, 4 refused to write (uncommitted changes in data/city/).
"""

import argparse
import copy
import json
import subprocess
import sys
from collections.abc import Callable
from datetime import date
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parent.parent
# Let "from scripts.city_refresh import ..." work when this file is run directly.
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.city_refresh import links, parse_permits  # noqa: E402
from scripts.city_refresh.compare import (  # noqa: E402
    Change,
    Findings,
    compare_apply_url,
    compare_chart,
    compare_contacts,
    compare_forms,
)
from scripts.city_refresh.fetch import (  # noqa: E402
    FetchResult,
    get_pages,
    make_client,
    pages_from_sources,
)
from scripts.city_refresh.write import (  # noqa: E402
    add_change_log_rows,
    apply_changes,
    atomic_write,
    change_log_row,
    dump_json,
    permits_problems,
    text_problems,
    uncommitted_changes,
)

# Which pages each part of the refresh reads (keys in permits.json -> sources).
PAGES_FOR = {
    "permits": ["permit_chart", "forms_page", "building_and_safety"],
    "contacts": ["building_and_safety", "contact_us"],
    "links": [],
}
DATA_FILES = {"permits.json": "permits", "city_contacts.json": "contacts"}

EXIT_DONE = 0
EXIT_PREVIEW_CHANGES = 1
EXIT_BLOCKED = 2
EXIT_PAGES_TO_SAVE = 3
EXIT_REFUSED = 4

TestRunner = Callable[[Path], tuple[bool, str]]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Refresh City permit data (doc 06).")
    parser.add_argument("--preview", action="store_true", help="show changes, write nothing")
    parser.add_argument(
        "--saved-only", action="store_true", help="no live requests; read saved pages only"
    )
    parser.add_argument("--only", choices=sorted(PAGES_FOR), help="refresh only one part")
    parser.add_argument(
        "--sources-dir",
        default=str(REPO_ROOT / "scripts" / "city_sources"),
        help="folder with browser-saved City pages (default: scripts/city_sources)",
    )
    return parser.parse_args(argv)


def parts_to_run(only: str | None) -> list[str]:
    return [only] if only else ["permits", "contacts", "links"]


def page_keys_for(parts: list[str]) -> list[str]:
    """Every page the chosen parts need, each once, in a stable order."""
    keys: list[str] = []
    for part in parts:
        for key in PAGES_FOR[part]:
            if key not in keys:
                keys.append(key)
    return keys


# ---------------------------------------------------------------- reading the pages


PageReader = Callable[[bytes, str], object]


def read_page(
    results: dict[str, FetchResult], key: str, reader: PageReader, findings: Findings
) -> tuple[bool, object]:
    """Run `reader(content, kind)` on one page. (False, None) when the page is missing or broken.

    A damaged or unexpected saved file is reported under "Not found"; the other pages still run.
    """
    result = results.get(key)
    if result is None or result.content is None:
        return False, None  # already listed under "Save this page"
    try:
        return True, reader(result.content, result.kind)
    except Exception as error:  # any parsing failure is reported, never fatal
        findings.not_found.append(f"{key}: could not read the page ({type(error).__name__})")
        return False, None


def _chart_rows(content: bytes, kind: str) -> list[list[str]]:
    if kind != "pdf":
        raise ValueError("the chart must be the PDF document")
    return parse_permits.chart_rows_from_pdf(content)


def _apply_link(content: bytes, kind: str) -> str | None:
    return parse_permits.link_for_label(content, kind, "Rancho Cordova Online")


def refresh_permits(permits: dict, results: dict[str, FetchResult]) -> Findings:
    """Chart -> permit answers, Forms page -> forms, Building and Safety -> apply_url."""
    findings = Findings()
    sources = permits["sources"]
    ok, rows = read_page(results, "permit_chart", _chart_rows, findings)
    if ok:
        findings.add(compare_chart(permits, rows, sources["permit_chart"]))
    ok, links = read_page(results, "forms_page", parse_permits.form_links, findings)
    if ok:
        findings.add(compare_forms(permits, links, sources["forms_page"]))
    ok, url = read_page(results, "building_and_safety", _apply_link, findings)
    if ok:
        findings.add(compare_apply_url(permits, url, sources["building_and_safety"]))
    return findings


def refresh_contacts(contacts: dict, permits: dict, results: dict[str, FetchResult]) -> Findings:
    """Permit Services phone and email (by label) from Building and Safety, then Contact Us."""
    findings = Findings()
    pages = []
    for key in ("building_and_safety", "contact_us"):
        ok, text = read_page(results, key, parse_permits.page_text, findings)
        if ok:
            pages.append((permits["sources"][key], text))
    if pages:
        findings.add(compare_contacts(contacts, pages))
    return findings


def link_check_sections(
    data_dir: Path, saved_only: bool, client: httpx.Client | None
) -> list[tuple[str, list[str]]]:
    """Check every URL in data/city/*.json. Reports only; nothing is changed (CITY-704 AC2)."""
    if saved_only:
        return [("Link check", ["- skipped: --saved-only makes no network requests"])]
    urls = links.collect_urls(data_dir)
    own_client = client is None
    client = client or make_client()
    try:
        results = links.check_links(urls, client)
    finally:
        if own_client:
            client.close()
    broken, blocked = links.report_lines(results)
    ok_count = sum(1 for result in results if result.status == "ok")
    summary = f"- {len(urls)} links: {ok_count} ok, {len(broken)} broken, {len(blocked)} blocked"
    return [
        ("Link check", [summary]),
        ("Broken links", broken),
        ("Blocked links, check by hand (the site refuses automated tools)", blocked),
    ]


# ---------------------------------------------------------------- writing


def prepare_file(file_name: str, data: dict, changes: list[Change], today: str) -> str:
    """Apply the allowed changes to a COPY and check the whole file (doc 06 §6).

    Returns the new file text. If the whole-file check fails, the changes are marked blocked.
    """
    updated = copy.deepcopy(data)
    apply_changes(updated, changes, today)
    text = dump_json(updated)
    problems = text_problems(text)
    if file_name == "permits.json":
        problems += permits_problems(updated)
    for change in changes:
        if problems and not change.blocked:
            change.blocked = "file check failed: " + "; ".join(problems)
    return text


def update_files(
    findings: Findings, data: dict[str, dict], data_dir: Path, today: str, preview: bool
) -> list[str]:
    """Check (and unless preview, write) each changed file. Returns the files written."""
    written, log_rows = [], []
    for file_name, content in data.items():
        changes = [c for c in findings.allowed if c.file == file_name]
        if not changes:
            continue
        text = prepare_file(file_name, content, changes, today)
        if preview or any(change.blocked for change in changes):
            continue
        atomic_write(data_dir / file_name, text)
        written.append(file_name)
        log_rows.append(change_log_row(today, file_name, changes))
    if log_rows:
        add_change_log_rows(data_dir.parent / "README.md", log_rows)
    return written


def run_unit_tests(repo_root: Path) -> tuple[bool, str]:
    """Run the unit tests after writing (B8). Returns (passed, pytest's summary line)."""
    result = subprocess.run(  # noqa: S603 - our own interpreter and a fixed pytest command
        [sys.executable, "-m", "pytest", "tests/unit", "-q"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    return result.returncode == 0, lines[-1] if lines else "no output from pytest"


# ---------------------------------------------------------------- the report (B3)


def source_lines(results: dict[str, FetchResult]) -> list[str]:
    """One line per page: where its content came from."""
    lines = []
    for key, result in results.items():
        if result.origin == "live":
            lines.append(f"- {key}: live ({result.page.url})")
        elif result.origin == "saved":
            lines.append(
                f"- {key}: saved copy {result.saved_path.name} (saved {result.saved_on}); "
                f"live: {result.live_note}"
            )
        else:
            lines.append(f"- {key}: NOT AVAILABLE; live: {result.live_note}")
    return lines


def save_page_lines(results: dict[str, FetchResult], sources_dir: Path) -> list[str]:
    """Tell the trainer exactly which page to save and where (doc 06 §2, AC3)."""
    lines = []
    for result in results.values():
        if result.origin == "missing":
            target = sources_dir / "permits" / f"{result.page.file_name}.pdf"
            lines.append(
                f"- Open {result.page.url} in a browser, Print -> Save as PDF, save as {target}"
            )
    return lines


def resave_lines(results: dict[str, FetchResult], today: date) -> list[str]:
    return [
        f"- {key}: {result.saved_path.name} was saved {result.saved_on}; save it again"
        for key, result in results.items()
        if result.needs_resave(today)
    ]


def _value(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)


def change_line(change: Change) -> str:
    if change.field == "forms":
        line = f"- `{change.where}`: {change.note}"
    else:
        line = f"- `{change.where}`: {_value(change.old)} -> {_value(change.new)}"
        if change.note:
            line += f" ({change.note})"
    if change.blocked:
        line += f" -- BLOCKED: {change.blocked}"
    return line + f" [source: {change.source_url}]"


def _section(title: str, lines: list[str]) -> list[str]:
    return ["", f"## {title}", *(lines or ["- none"])]


def build_report(
    findings: Findings,
    results: dict[str, FetchResult],
    sources_dir: Path,
    today: date,
    preview: bool,
    written: list[str],
    extra_sections: list[tuple[str, list[str]]],
) -> str:
    mode = "preview: nothing written" if preview else f"written: {', '.join(written) or 'nothing'}"
    to_save = save_page_lines(results, sources_dir)
    lines = [f"# City data refresh, {today} ({mode})"]
    lines += _section("Sources", source_lines(results))
    lines += _section("Save this page", to_save)
    lines += _section(
        "Re-save this page (saved copy older than 120 days)", resave_lines(results, today)
    )
    lines += _section("Changes", [change_line(c) for c in findings.allowed])
    lines += _section("Blocked changes (not written)", [change_line(c) for c in findings.blocked])
    lines += _section("Not found (kept as is)", [f"- {item}" for item in findings.not_found])
    lines += _section(
        "New on City site (not in permits.json; add by hand, the tool never creates projects)",
        [f"- {label}" for label in findings.new_on_site],
    )
    lines += _section("Check by hand", [f"- {note}" for note in findings.notes])
    for title, section_lines in extra_sections:
        lines += _section(title, section_lines)
    changed, blocked = len(findings.allowed), len(findings.blocked)
    lines += ["", f"{changed} changed, {blocked} blocked, {len(to_save)} pages to save"]
    return "\n".join(lines) + "\n"


def save_report(repo_root: Path, report: str, today: date) -> Path:
    folder = repo_root / "scripts" / "output"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"city-refresh-{today:%Y%m%d}.md"
    path.write_text(report, encoding="utf-8")
    return path


# ---------------------------------------------------------------- the run


def exit_code(findings: Findings, pages_to_save: int, preview: bool, tests_ok: bool) -> int:
    if findings.blocked or not tests_ok:
        return EXIT_BLOCKED
    if pages_to_save:
        return EXIT_PAGES_TO_SAVE
    if preview and findings.allowed:
        return EXIT_PREVIEW_CHANGES
    return EXIT_DONE


def refuse_reason(repo_root: Path) -> str:
    """Why a writing run must not start, or '' (doc 06 B6: git is the backup)."""
    status = uncommitted_changes(repo_root)
    if status is None:
        return "git could not check data/city/ (is this a git checkout?)"
    if status:
        return "data/city/ has uncommitted changes; commit or stash them first:\n" + status
    return ""


def load_data(data_dir: Path) -> dict[str, dict]:
    return {name: json.loads((data_dir / name).read_text("utf-8")) for name in DATA_FILES}


def run(
    args: argparse.Namespace,
    repo_root: Path = REPO_ROOT,
    client: httpx.Client | None = None,
    run_tests: TestRunner = run_unit_tests,
    today: date | None = None,
) -> int:
    today = today or date.today()
    if not args.preview:
        reason = refuse_reason(repo_root)
        if reason:
            print(f"Refusing to write: {reason}")
            return EXIT_REFUSED

    data_dir = repo_root / "data" / "city"
    data = load_data(data_dir)
    sources_dir = Path(args.sources_dir)
    parts = parts_to_run(args.only)
    pages = pages_from_sources(data["permits.json"]["sources"], page_keys_for(parts))
    results = get_pages(pages, sources_dir, args.saved_only, client)

    findings = Findings()
    if "permits" in parts:
        findings.add(refresh_permits(data["permits.json"], results))
    if "contacts" in parts:
        findings.add(refresh_contacts(data["city_contacts.json"], data["permits.json"], results))
    extra = link_check_sections(data_dir, args.saved_only, client) if "links" in parts else []

    written = update_files(findings, data, data_dir, today.isoformat(), args.preview)
    tests_ok = True
    if written:
        tests_ok, summary = run_tests(repo_root)
        note = "" if tests_ok else " -- FAILED: review `git diff`, undo with `git restore data/`"
        extra.append(("Unit tests after writing", [f"- {summary}{note}"]))

    report = build_report(findings, results, sources_dir, today, args.preview, written, extra)
    print(report)
    print(f"Report saved to {save_report(repo_root, report, today)}")
    return exit_code(findings, len(save_page_lines(results, sources_dir)), args.preview, tests_ok)


def main(argv: list[str] | None = None) -> int:
    # The report has City text in it; never crash on a console that can't show a character.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    return run(parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
