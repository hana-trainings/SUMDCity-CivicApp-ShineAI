"""CITY-410: the no-promise guard for grant text."""

import pytest

from app.services import llm


@pytest.mark.parametrize(
    "text",
    [
        "You will receive $5,000 from the City.",
        "Your project is guaranteed to be funded.",
        "Congratulations, you are awarded the grant!",
        "You qualify for $10,000.",
        "The application has been approved.",
    ],
)
def test_unsafe_grant_text_is_caught(text):
    assert llm.makes_grant_claim(text)


@pytest.mark.parametrize(
    "text",
    [
        "You may be eligible; City staff decide.",
        "The City Council reviews applications in April.",
        "Our project will help kids in the park.",
        "We plan to apply for the Micro Grant.",
        "Funding decisions are made by the City.",
    ],
)
def test_safe_grant_text_passes(text):
    assert not llm.makes_grant_claim(text)


def test_invented_dollar_amount_is_caught():
    facts = '{"budget": "$2,000 for balls"}'
    assert llm.unsupported_facts("We need $2,000 for balls.", facts) == []
    assert llm.unsupported_facts("We need $2,000.00 in total.", facts) == []
    assert llm.unsupported_facts("We need $7,500 for staff.", facts) == ["$7,500"]


def test_invented_date_is_caught():
    facts = "The event is on June 5, 2027."
    assert llm.unsupported_facts("It happens on June 5, 2027.", facts) == []
    assert llm.unsupported_facts("It starts March 1, 2027.", facts) == ["March 1, 2027"]
