"""Loads lookup data from the data/ folder (CORE-03).

Every rate, ZIP, phone number, rebate and safety keyword lives in JSON under data/
(see data/README.md). Services read it ONLY through load_json, never by opening files.

Why functools.lru_cache and not st.cache_data? Services must stay plain Python so the
unit tests can run them without Streamlit. The files are small and never change while
the app runs, so caching them for the life of the process is safe.
"""

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"


class SeedDataError(Exception):
    """A data file is missing or is not valid JSON. The message names the file."""


@lru_cache(maxsize=64)
def load_json(relative_path: str) -> dict[str, Any]:
    """Load one data file, e.g. load_json("smud/benchmarks.json"). Cached after the first call.

    Treat the returned dict as READ-ONLY: it is shared by every caller.
    """
    path = DATA_DIR / relative_path
    if not path.is_file():
        raise SeedDataError(f"Data file not found: data/{relative_path}")
    try:
        with path.open(encoding="utf-8") as handle:
            return json.load(handle)
    except json.JSONDecodeError as error:
        raise SeedDataError(f"Data file is not valid JSON: data/{relative_path}") from error


def data_vintage() -> str:
    """The "Data last updated" date for the UI, from smud/metadata.json ("unknown" if absent)."""
    try:
        return str(load_json("smud/metadata.json").get("last_refreshed", "unknown"))
    except SeedDataError:
        return "unknown"


def last_updated(relative_path: str) -> str:
    """The `last_updated` date of one data file, e.g. "2026-11-27" ("unknown" if absent).

    City pages show it as "Data last refreshed" (doc 04 section 3.3, NFR-CITY-04).
    """
    try:
        return str(load_json(relative_path).get("last_updated", "unknown"))
    except SeedDataError:
        return "unknown"
