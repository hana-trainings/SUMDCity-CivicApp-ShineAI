"""CITY-308: the no-guarantee guard for permit text."""

import pytest

from app.services import llm


@pytest.mark.parametrize(
    "text",
    [
        "Good news: you don't need a permit for that.",
        "No permit is needed for a small shed.",
        "Your permit is approved.",
        "This is guaranteed to pass inspection.",
        "You can skip the permit for a fence.",
        "The permit costs $350.",
        "A shed that size doesn't require a permit.",
    ],
)
def test_unsafe_permit_text_is_caught(text):
    assert llm.makes_permit_claim(text)


@pytest.mark.parametrize(
    "text",
    [
        "A permit is required for a water heater.",
        "A permit expires one year after it is issued.",
        "You may not need a permit; Permit Services can confirm.",
        "Plan review usually takes 10 to 15 business days.",
        "Ask Permit Services for an estimate.",
    ],
)
def test_safe_permit_text_passes(text):
    assert not llm.makes_permit_claim(text)


def test_smud_phrases_still_work():
    assert llm.makes_approval_claim("You qualify for the rebate.")
    assert not llm.makes_approval_claim("You may be eligible; SMUD decides.")
