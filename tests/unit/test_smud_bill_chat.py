"""SMUD-201 / SMUD-203: the bill comparison chat, without and with a (fake) LLM."""

import pytest

from app.services import llm
from app.services.smud import bill_chat


def say(state, text: str) -> None:
    """What the chat panel does: add the user message, then call respond."""
    state.add_user(text)
    bill_chat.respond(state, text)


def last(state):
    return state.messages[-1]


def test_greeting_offers_demo_starter_chip():
    state = bill_chat.start()
    assert state.status == "collecting"
    assert last(state).choices[0].value == bill_chat.DEMO_STARTER


def test_demo_starter_goes_straight_to_results():
    state = bill_chat.start()
    say(state, bill_chat.DEMO_STARTER)
    assert state.fields == {
        "bill_amount": 145.0,
        "kwh_usage": 750.0,
        "zip_code": "95814",
        "home_size_sqft": 1800,
        "occupants": 4,
        "housing_type": "single_family",
    }
    assert state.status == "reported"
    block = last(state).block
    assert block["type"] == "bill_result"
    assert block["data"]["cost_per_kwh"] == pytest.approx(0.1933, abs=1e-4)
    assert block["data"]["privacy_note"]


def test_missing_fields_are_asked_one_at_a_time():
    state = bill_chat.start()
    say(state, "My bill was $120")
    assert state.step == "kwh_usage" and last(state).content.endswith("?")
    say(state, "800")
    assert state.fields["kwh_usage"] == 800
    assert state.step == "zip_code"
    say(state, "95820")
    assert state.step == "housing_type"
    values = [c.value for c in last(state).choices]
    assert values == ["single_family", "multifamily", "condo", "townhouse"]
    say(state, "townhouse")  # a chip sends its value
    assert state.step == "home_size_sqft"
    say(state, "not sure")
    assert state.fields["home_size_sqft"] == 1800  # townhouse default from the seed
    assert "home_size_sqft" in state.data["assumed"]
    say(state, "two people")
    assert state.status == "reported"
    assert last(state).block["data"]["assumed"] == ["home_size_sqft"]


@pytest.mark.parametrize("zip_code", ["90210", "95677"])
def test_out_of_territory_zip_gets_soft_message_and_no_results(zip_code):
    state = bill_chat.start()
    say(state, f"My bill was $145 for 750 kWh, ZIP {zip_code}, single family 1800 sqft, 4 people")
    assert state.status == "collecting"
    assert "zip_code" not in state.fields
    assert "service area" in last(state).content
    assert "smud.org" in last(state).content  # official lookup link
    assert not any(m.block for m in state.messages)
    say(state, "95814")  # the other answers were kept
    assert state.status == "reported"


def test_unclear_answer_is_asked_again_softly():
    state = bill_chat.start()
    say(state, "hello there")
    assert "didn't catch" in last(state).content
    assert state.status == "collecting"


def test_big_kwh_is_not_mistaken_for_a_zip():
    found = bill_chat.extract_fields("I used 12000 kWh and paid 300 dollars")
    assert found == {"kwh_usage": 12000, "bill_amount": 300}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("we live in a condo", "condo"),
        ("our townhome", "townhouse"),
        ("small apartment", "multifamily"),
        ("a house in midtown", "single_family"),
        ("multifamily", "multifamily"),
    ],
)
def test_housing_words(text, expected):
    assert bill_chat.extract_fields(text)["housing_type"] == expected


def test_occupant_phrases():
    assert bill_chat.extract_fields("family of five")["occupants"] == 5
    assert bill_chat.extract_fields("it's just me")["occupants"] == 1


def test_follow_up_without_llm_recaps_report():
    state = bill_chat.start()
    say(state, bill_chat.DEMO_STARTER)
    say(state, "Why is my bill high?")
    assert state.status == "reported"
    assert "ZIP 95814" in last(state).content
    assert last(state).block is None


def test_follow_up_uses_llm_with_report_data(fake_llm):
    state = bill_chat.start()
    say(state, bill_chat.DEMO_STARTER)
    fake_llm.replies.append("Your usage is 21% above the ZIP average, about $0.19 per kWh.")
    say(state, "Why is my bill high?")
    assert r"\$0.19" in last(state).content  # $ escaped for Markdown
    sent = fake_llm.calls[-1][-1]["content"]
    assert '"cost_per_kwh"' in sent


def test_follow_up_llm_error_falls_back(fake_llm):
    state = bill_chat.start()
    say(state, bill_chat.DEMO_STARTER)
    fake_llm.replies.append(llm.LLMError("down"))
    say(state, "Why?")
    assert "only explain the numbers" in last(state).content


def test_llm_extracts_when_rules_miss_and_values_are_validated(fake_llm):
    state = bill_chat.start()
    fake_llm.replies.append(
        {
            "reply": "Thanks!",
            "extracted_fields": {
                "bill_amount": "one-forty",  # not a number: rejected
                "kwh_usage": 640,
                "housing_type": "castle",  # not allowed: rejected
            },
        }
    )
    say(state, "it was around six hundred forty kilowatt hours")
    assert state.fields == {"kwh_usage": 640}
    assert state.step == "bill_amount"


def test_new_numbers_after_report_rerun_and_old_card_is_superseded():
    state = bill_chat.start()
    say(state, bill_chat.DEMO_STARTER)
    say(state, "what if it was 600 kWh")
    blocks = [m.block for m in state.messages if m.block]
    assert len(blocks) == 2
    assert blocks[0]["superseded"] is True and "superseded" not in blocks[1]
    assert blocks[1]["data"]["kwh_usage"] == 600


def test_start_again_clears_fields_but_keeps_upload_bookkeeping():
    state = bill_chat.start()
    state.data["processed_files"] = ["abc"]
    say(state, bill_chat.DEMO_STARTER)
    say(state, bill_chat.START_AGAIN)
    assert state.fields == {} and state.status == "collecting"
    assert state.data["processed_files"] == ["abc"]
    assert state.step == "bill_amount"
