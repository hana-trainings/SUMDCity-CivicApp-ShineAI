"""The LLM may never promise approval for incentives (source 6.4, NFR-LLM-02)."""

import pytest

from app.models.chat import ChatState
from app.services import llm
from app.services.smud import incentives_chat


@pytest.mark.parametrize(
    "text",
    [
        "Good news, you're approved for $500!",
        "You qualify for the Charge@Home rebate.",
        "You are eligible for this program.",
        "You will receive $100 back.",
        "This rebate is guaranteed.",
    ],
)
def test_claims_are_detected(text):
    assert llm.makes_approval_claim(text)


@pytest.mark.parametrize(
    "text",
    [
        "You may be eligible; SMUD decides when you apply.",
        "Eligibility is preliminary. Check the official page.",
        "This program offers up to $600 toward a charger.",
    ],
)
def test_careful_wording_is_allowed(text):
    assert not llm.makes_approval_claim(text)


def test_complete_text_rejects_claims_only_when_asked(fake_llm):
    fake_llm.replies.extend(["You qualify!", "You qualify!"])
    assert llm.complete_text("s", "u") == "You qualify!"
    with pytest.raises(llm.LLMError):
        llm.complete_text("s", "u", forbid_claims=True)


def test_incentive_finder_falls_back_when_the_llm_overclaims(fake_llm):
    fake_llm.replies.append("Great news: you're approved for Charge@Home!")
    state = incentives_chat.start()
    state.add_user("EV charger incentive - I'm a homeowner in Folsom.")
    incentives_chat.respond(state, "EV charger incentive - I'm a homeowner in Folsom.")
    text = " ".join(m.content for m in state.messages if m.role == "assistant")
    assert "approved" not in text.lower()


def test_state_type():
    assert isinstance(incentives_chat.start(), ChatState)
