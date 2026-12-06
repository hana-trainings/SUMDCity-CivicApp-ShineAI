"""CITY-402: grant data model, loader and cycle status."""

from datetime import date

import pytest

from app.services.city import grants
from app.services.seed_data import load_json


def test_all_programs_load_with_dates_as_date():
    programs = grants.load_programs()
    assert [p.id for p in programs] == [p["id"] for p in load_json("city/grants.json")["programs"]]
    ceif = grants.get_program("ceif")
    assert ceif.cycle.closes == date(2026, 3, 13)
    assert grants.get_program("micro_grant").amount_max == 10000
    assert grants.get_program("nope") is None


@pytest.mark.parametrize(
    ("today", "expected"),
    [
        (date(2026, 1, 15), "upcoming"),
        (date(2026, 2, 9), "open"),  # opening day
        (date(2026, 3, 13), "open"),  # closing day still counts
        (date(2026, 3, 14), "closed"),
        (date(2026, 12, 6), "closed"),
    ],
)
def test_ceif_cycle_status(today, expected):
    assert grants.cycle_status(grants.get_program("ceif"), today) == expected


def test_rolling_program_is_unknown():
    assert grants.cycle_status(grants.get_program("micro_grant"), date(2026, 12, 6)) == "unknown"
