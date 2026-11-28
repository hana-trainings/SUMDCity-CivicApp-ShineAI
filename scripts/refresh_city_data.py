"""Refresh City permit data from the City website or browser-saved copies (doc 06).

Usage (from the repo root, virtual environment on):
    python scripts/refresh_city_data.py                 # refresh and write validated changes
    python scripts/refresh_city_data.py --preview       # same, but write nothing
    python scripts/refresh_city_data.py --saved-only    # no live requests; saved pages only
    python scripts/refresh_city_data.py --only permits  # permits | contacts | links
"""

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
# Let "from scripts.city_refresh import ..." work when this file is run directly.
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.city_refresh.fetch import FetchResult, get_pages, pages_from_sources  # noqa: E402

# Which pages each part of the refresh reads (keys in permits.json -> sources).
PAGES_FOR = {
    "permits": ["permit_chart", "forms_page", "building_and_safety"],
    "contacts": ["building_and_safety", "contact_us"],
    "links": [],
}

EXIT_DONE = 0
EXIT_PAGES_TO_SAVE = 3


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


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    sources_dir = Path(args.sources_dir)
    permits = json.loads((REPO_ROOT / "data" / "city" / "permits.json").read_text("utf-8"))
    pages = pages_from_sources(permits["sources"], page_keys_for(parts_to_run(args.only)))
    results = get_pages(pages, sources_dir, saved_only=args.saved_only)

    print("Sources")
    print("\n".join(source_lines(results)) or "- none needed")
    to_save = save_page_lines(results, sources_dir)
    if to_save:
        print("\nSave this page")
        print("\n".join(to_save))
    return EXIT_PAGES_TO_SAVE if to_save else EXIT_DONE


if __name__ == "__main__":
    sys.exit(main())
