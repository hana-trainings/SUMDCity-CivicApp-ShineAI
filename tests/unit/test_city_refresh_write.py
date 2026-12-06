"""City refresh tool, merging and writing (CITY-703). Works on temp copies, never on data/."""

import json
import subprocess
from pathlib import Path

from scripts.city_refresh import write
from scripts.city_refresh.compare import Change

DATA = Path(__file__).resolve().parents[2] / "data"


def _change(**fields) -> Change:
    base = {
        "file": "permits.json",
        "section": "project",
        "entry_id": "fence",
        "field": "exempt_when",
        "old": "old",
        "new": "new",
        "source_url": "https://www.cityofranchocordova.org/x",
    }
    return Change(**{**base, **fields})


def test_layout_matches_the_hand_written_files():
    # Writing the files back unchanged must not change a single byte (so git diffs stay small).
    for name in ("permits.json", "city_contacts.json"):
        text = (DATA / "city" / name).read_bytes().decode("utf-8").replace("\r\n", "\n")
        assert write.dump_json(json.loads(text)) == text, name


def test_apply_changes_sets_only_the_field_and_dates():
    data = json.loads((DATA / "city" / "permits.json").read_text("utf-8"))
    keys_before = [list(p) for p in data["projects"]]

    applied = write.apply_changes(
        data, [_change(new="No permit if under 8 feet high.")], "2027-01-15"
    )

    fence = next(p for p in data["projects"] if p["id"] == "fence")
    assert applied == 1
    assert fence["exempt_when"] == "No permit if under 8 feet high."
    assert fence["verified_on"] == "2027-01-15"
    assert data["last_updated"] == "2027-01-15"
    assert [list(p) for p in data["projects"]] == keys_before  # same keys, same order
    other = next(p for p in data["projects"] if p["id"] == "shed")
    assert other["verified_on"] == "2026-11-27"


def test_blocked_changes_are_not_applied():
    data = json.loads((DATA / "city" / "permits.json").read_text("utf-8"))

    applied = write.apply_changes(data, [_change(blocked="no")], "2027-01-15")

    assert applied == 0
    assert data["last_updated"] != "2027-01-15"


def test_contact_and_shared_changes():
    data = {
        "last_updated": "x",
        "contacts": {"permit_services": {"phone": "1", "verified_on": "x"}},
        "shared": {"apply_url": "a", "verified_on": "x"},
    }
    changes = [
        _change(
            file="city_contacts.json",
            section="contact",
            entry_id="permit_services",
            field="phone",
            new="2",
        ),
        _change(section="shared", entry_id="", field="apply_url", new="b"),
    ]

    write.apply_changes(data, changes, "2027-01-15")

    assert data["contacts"]["permit_services"] == {"phone": "2", "verified_on": "2027-01-15"}
    assert data["shared"] == {"apply_url": "b", "verified_on": "2027-01-15"}


def test_atomic_write_keeps_crlf_and_leaves_no_temp_file(tmp_path):
    path = tmp_path / "file.json"
    path.write_bytes(b'{\r\n  "a": 1\r\n}\r\n')

    write.atomic_write(path, '{\n  "a": 2\n}\n')

    assert path.read_bytes() == b'{\r\n  "a": 2\r\n}\r\n'
    assert [p.name for p in tmp_path.iterdir()] == ["file.json"]


def test_whole_file_rules():
    good = {"projects": [{"id": "a", "permit_required": "depends", "questions": [{"id": "q"}]}]}
    bad = {"projects": [{"id": "a", "permit_required": "depends", "questions": []}]}

    assert write.permits_problems(good) == []
    assert write.permits_problems(bad) == ["a: a 'depends' project needs questions"]
    assert write.text_problems("{") != []


def test_change_log_row_goes_at_the_end_of_the_city_table(tmp_path):
    readme = tmp_path / "README.md"
    readme.write_bytes(
        b"### City change log\r\n\r\n| Date | File | Change |\r\n|---|---|---|\r\n"
        b"| 2026-11-27 | all | First |\r\n\r\n## Next section\r\n"
    )
    row = write.change_log_row("2027-01-15", "permits.json", [_change(old="a", new="b")])

    assert write.add_change_log_rows(readme, [row])

    lines = readme.read_bytes().decode("utf-8").split("\r\n")
    expected = "| 2027-01-15 | `city/permits.json` | Refresh tool (doc 06): "
    assert lines[5] == expected + 'projects[fence].exempt_when: "a" → "b" |'
    assert lines[6] == ""
    assert lines[7] == "## Next section"


def test_missing_change_log_table_is_reported(tmp_path):
    readme = tmp_path / "README.md"
    readme.write_text("# no table\n", encoding="utf-8")

    assert not write.add_change_log_rows(readme, ["| row |"])


def test_uncommitted_changes_in_data_city(tmp_path):
    def git(*args):
        subprocess.run(  # noqa: S603 - fixed git command in a temp folder
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],  # noqa: S607
            cwd=tmp_path,
            check=True,
            capture_output=True,
        )

    assert write.uncommitted_changes(tmp_path) is None  # not a git checkout: can't tell
    git("init", "-q")
    (tmp_path / "data" / "city").mkdir(parents=True)
    (tmp_path / "data" / "city" / "permits.json").write_text("{}\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-q", "-m", "start")
    assert write.uncommitted_changes(tmp_path) == ""

    (tmp_path / "data" / "city" / "permits.json").write_text('{"a": 1}\n', encoding="utf-8")

    assert "permits.json" in write.uncommitted_changes(tmp_path)
