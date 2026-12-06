"""CITY-407: deadlines and reporting card with fixed dates."""

from datetime import date

import pytest

from app.services.city import grant_chat, grants


def ceif():
    return grants.get_program("ceif")


@pytest.mark.parametrize(
    ("today", "expected"),
    [
        (date(2026, 1, 20), "Opens on Feb 9, 2026. Closes on Mar 13, 2026."),
        (date(2026, 3, 1), "Open now. Closes on Mar 13, 2026: 12 days left."),
        (date(2026, 3, 13), "Open now. Closes on Mar 13, 2026: Closes today."),
        (date(2026, 3, 14), "The last cycle (FY 2026/27) closed on Mar 13, 2026."),
    ],
)
def test_ceif_status_text(today, expected):
    assert grants.status_text(ceif(), today).startswith(expected)


def test_days_left():
    assert grants.days_left(ceif(), date(2026, 3, 1)) == 12
    assert grants.days_left(ceif(), date(2026, 3, 13)) == 0
    assert grants.days_left(ceif(), date(2026, 3, 14)) is None


def test_closed_card_says_when_it_usually_opens():
    block = grants.deadlines_block(ceif(), date(2026, 12, 6), 1)
    assert block["badge"] == "Closed"
    assert "first week of February" in block["lines"][0]
    assert "Check the City page for the next one." in block["lines"][0]


def test_ceif_card_has_early_deadline_reporting_and_link():
    block = grants.deadlines_block(ceif(), date(2026, 12, 6), 1)
    text = " ".join(block["lines"])
    assert "**Earlier deadline:**" in text
    assert "Outcomes Reports" in text and "Use of Funds Reports" in text
    assert "Standard Reporting Requirements" in [name for name, _ in block["links"]]
    assert block["last_updated"] == "2026-11-27"


def test_micro_grant_is_rolling_with_reimbursement():
    block = grants.deadlines_block(grants.get_program("micro_grant"), date(2026, 12, 6), 1)
    assert block["badge"] == "Rolling"
    assert any("receipts" in line for line in block["lines"])


def test_deadlines_chip_uses_today(monkeypatch):
    monkeypatch.setattr(grant_chat, "_today", lambda: date(2026, 3, 1))
    state = grant_chat.start()
    grant_chat.respond(state, "program:ceif")
    grant_chat.respond(state, grant_chat.DEADLINES)
    assert state.messages[-1].block["badge"] == "Open now"
