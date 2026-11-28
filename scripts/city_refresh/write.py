"""Merge validated changes into the JSON files and write them safely (CITY-703, doc 06 B5-B8).

- Merge, don't replace: only the changed fields are set; every other key and the key order stay.
- Atomic: write a temp file next to the target, then replace it in one step.
- Same layout as the hand-written files (2-space indent, short lists on one line, final newline),
  so `git diff` shows only the fields that really changed.
"""

import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from scripts.city_refresh.compare import PERMIT_VALUES, Change

CHANGE_LOG_HEADING = "### City change log"


# ---------------------------------------------------------------- JSON layout


def _is_flat(value: dict | list) -> bool:
    """True when a list or dict holds only plain values (no lists or dicts inside)."""
    items = value.values() if isinstance(value, dict) else value
    return all(not isinstance(item, (dict, list)) for item in items)


def _scalar(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _render(value: Any, level: int, in_list: bool) -> str:
    """Layout used by the data files: flat lists inline, flat dicts inline only inside a list
    (e.g. a form {"name", "url"} or a question's chips), everything else one key per line."""
    pad, inner = "  " * level, "  " * (level + 1)
    if isinstance(value, dict):
        if not value:
            return "{}"
        if in_list and _is_flat(value):
            return "{" + ", ".join(f"{_scalar(k)}: {_scalar(v)}" for k, v in value.items()) + "}"
        lines = [f"{inner}{_scalar(k)}: {_render(v, level + 1, in_list)}" for k, v in value.items()]
        return "{\n" + ",\n".join(lines) + "\n" + pad + "}"
    if isinstance(value, list):
        if not value:
            return "[]"
        if _is_flat(value):
            return "[" + ", ".join(_scalar(item) for item in value) + "]"
        lines = [f"{inner}{_render(item, level + 1, True)}" for item in value]
        return "[\n" + ",\n".join(lines) + "\n" + pad + "]"
    return _scalar(value)


def dump_json(data: dict) -> str:
    """The text of a data file, with a final newline."""
    return _render(data, 0, False) + "\n"


def atomic_write(path: Path, text: str) -> None:
    """Write UTF-8 text through a temp file, then replace the target in one step.

    Keeps the file's current line endings (Windows checkouts may use CRLF).
    """
    newline = "\r\n" if path.is_file() and b"\r\n" in path.read_bytes() else "\n"
    handle, temp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline=newline) as temp_file:
            temp_file.write(text)
        os.replace(temp_name, path)
    except BaseException:
        Path(temp_name).unlink(missing_ok=True)
        raise


# ---------------------------------------------------------------- merging changes


def _entry_for(data: dict, change: Change) -> dict:
    """The dict in the JSON that holds the changed field."""
    if change.section == "project":
        for project in data["projects"]:
            if project["id"] == change.entry_id:
                return project
        raise KeyError(f"project {change.entry_id} not in {change.file}")
    if change.section == "contact":
        return data["contacts"][change.entry_id]
    return data["shared"]


def apply_changes(data: dict, changes: list[Change], today: str) -> int:
    """Set every ALLOWED change on `data` (in place). Returns how many were applied.

    Sets verified_on on each changed entry (when it has one) and last_updated on the file.
    """
    applied = 0
    for change in changes:
        if change.blocked:
            continue
        entry = _entry_for(data, change)
        entry[change.field] = change.new
        if "verified_on" in entry:
            entry["verified_on"] = today
        applied += 1
    if applied and "last_updated" in data:
        data["last_updated"] = today
    return applied


# ---------------------------------------------------------------- whole-file checks (doc 06 §6)


def permits_problems(data: dict) -> list[str]:
    """The same rules the permits.json schema test checks, run BEFORE writing."""
    problems = []
    for project in data.get("projects", []):
        pid = project.get("id")
        if project.get("permit_required") not in PERMIT_VALUES:
            problems.append(f"{pid}: permit_required must be yes, no or depends")
        if project.get("permit_required") == "depends" and not project.get("questions"):
            problems.append(f"{pid}: a 'depends' project needs questions")
    return problems


def text_problems(text: str) -> list[str]:
    """The new file text must load as JSON again."""
    try:
        json.loads(text)
    except json.JSONDecodeError as error:
        return [f"not valid JSON: {error}"]
    return []


# ---------------------------------------------------------------- git and the change log


def uncommitted_changes(repo_root: Path, folder: str = "data/city") -> str | None:
    """'' when `folder` has no uncommitted changes, the git status lines when it has,
    or None when git can't tell (then we refuse to write, to be safe)."""
    try:
        result = subprocess.run(  # noqa: S603 - fixed git command, no user input
            ["git", "status", "--porcelain", "--", folder],  # noqa: S607
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip()


def change_log_row(today: str, file_name: str, changes: list[Change]) -> str:
    """One row for the "City change log" table in data/README.md."""
    parts = []
    for change in changes:
        if change.field == "forms":
            parts.append(f"{change.where}: {change.note}")
        else:
            parts.append(f"{change.where}: {_short(change.old)} → {_short(change.new)}")
    summary = "; ".join(parts).replace("|", "/")
    return f"| {today} | `city/{file_name}` | Refresh tool (doc 06): {summary} |"


def _short(value: Any, limit: int = 60) -> str:
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) <= limit else text[: limit - 3] + '..."'


def add_change_log_rows(readme: Path, rows: list[str]) -> bool:
    """Add rows at the end of the "City change log" table. False if the table is not found."""
    lines = readme.read_bytes().decode("utf-8").splitlines()
    if CHANGE_LOG_HEADING not in lines:
        return False
    index = lines.index(CHANGE_LOG_HEADING) + 1
    # Skip blank lines to the table, then walk to its last row.
    while index < len(lines) and not lines[index].startswith("|"):
        index += 1
    while index < len(lines) and lines[index].startswith("|"):
        index += 1
    lines[index:index] = rows
    atomic_write(readme, "\n".join(lines) + "\n")  # atomic_write keeps the file's CRLF/LF
    return True
