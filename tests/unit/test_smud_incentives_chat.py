"""Incentive Finder chat flow (SMUD-401, SMUD-402). Offline: smud.org search is faked."""

import pytest

from app.models.smud_incentives import SearchHit
from app.services import llm
from app.services.smud import incentives_chat
from app.services.smud.smud_search import SmudSearchError

HIT = SearchHit(
    title="SMUD Charge@Home incentive",
    url="https://www.smud.org/Going-Green/Electric-Vehicles/Charge-at-Home-application-page",
    snippet="Apply for your Charge at Home incentive with SMUD.",
)
APPROVAL_WORDS = ("you are approved", "you're approved", "you qualify", "you are eligible")


@pytest.fixture(autouse=True)
def fake_search(monkeypatch):
    """No network: every search returns one hit unless a test changes `calls`."""
    calls: list[str] = []

    def fake(query, *, fallback_queries=None, max_hits=6):
        calls.append(query)
        return [HIT]

    monkeypatch.setattr(incentives_chat, "search_smud", fake)
    return calls


def chat(*messages: str):
    state = incentives_chat.start()
    for text in messages:
        state.add_user(text)  # the chat panel adds the user message before respond()
        incentives_chat.respond(state, text)
    return state


def last(state):
    return state.messages[-1]


def assert_no_approval_claims(state):
    for message in state.messages:
        if message.role == "assistant":
            assert not any(word in message.content.lower() for word in APPROVAL_WORDS)


def test_greeting_offers_demo_starter_and_equipment_chips():
    state = incentives_chat.start()
    labels = [c.label for c in last(state).choices]
    assert incentives_chat.DEMO_STARTER in labels
    assert "EV charger" in labels


def test_demo_starter_goes_straight_to_results(fake_search):
    state = chat(incentives_chat.DEMO_STARTER)
    message = last(state)
    assert state.status == "reported"
    assert len(state.messages) == 3  # greeting, user, results: no extra questions
    block = message.block
    assert block["type"] == "incentive_results"
    assert block["programs"][0]["program_id"] == "smud_charge_at_home"
    assert block["programs"][0]["official_url"].startswith("https://")
    assert "Preliminary" in block["disclaimer"]
    assert block["hits"][0]["title"] == HIT.title
    assert block["live_status"] == "ok"
    assert fake_search == ["Charge@Home"]
    assert_no_approval_claims(state)


def test_out_of_territory_gets_soft_message_and_no_programs():
    state = chat("EV charger incentive, I live in Roseville")
    message = last(state)
    assert message.block is None
    assert "service area" in message.content
    assert "myaccount.smud.org" in message.content
    assert state.status == "collecting"
    assert_no_approval_claims(state)


def test_customer_can_say_they_are_in_territory_after_all():
    state = chat("EV charger incentive, I live in Roseville", "I'm in SMUD territory")
    assert last(state).block["programs"][0]["program_id"] == "smud_charge_at_home"


def test_vague_message_asks_for_equipment_with_chips():
    state = chat("hello")
    assert "EV charger" in [c.label for c in last(state).choices]
    assert last(state).content.endswith("?")


def test_heat_pump_water_heater_asks_fuel_once_then_shows_results():
    state = chat("heat pump water heater, I'm a homeowner")
    assert [c.label for c in last(state).choices] == ["Gas", "Propane", "Electric", "Not sure"]
    incentives_chat.respond(state, "Gas")
    ids = [p["program_id"] for p in last(state).block["programs"]]
    assert ids[0] == "hp_water_heater"


def test_not_sure_fuel_still_shows_results():
    state = chat("heat pump for heating, homeowner", "Not sure")
    assert "hp_hvac_residential" in [p["program_id"] for p in last(state).block["programs"]]


def test_appliances_without_applicant_default_to_homeowner_with_chips():
    state = chat("appliance rebates")
    message = last(state)
    assert "energy_star_refrigerator" in [p["program_id"] for p in message.block["programs"]]
    assert "assumed you're a homeowner" in message.content
    assert [c.label for c in message.choices] == ["Homeowner", "Renter", "Landlord", "Business"]


def test_changing_applicant_reruns_results():
    state = chat("appliance rebates", "Business")
    message = last(state)
    assert message.block["programs"] == []
    assert "live search" in message.content.lower()


def test_income_chip_adds_income_programs():
    state = chat("heat pump heating, homeowner, gas")
    assert [c.value for c in last(state).choices] == [incentives_chat.INCOME_TEXT]
    incentives_chat.respond(state, incentives_chat.INCOME_TEXT)
    ids = [p["program_id"] for p in last(state).block["programs"]]
    assert "income_qualified_weatherization" in ids


def test_live_search_failure_keeps_catalog_results(monkeypatch):
    def down(query, **kwargs):
        raise SmudSearchError("smud.org search is unavailable right now")

    monkeypatch.setattr(incentives_chat, "search_smud", down)
    state = chat(incentives_chat.DEMO_STARTER)
    message = last(state)
    assert message.block["programs"]
    assert message.block["live_status"] == "unavailable"
    assert "unavailable" in message.content


def test_follow_up_is_answered_from_shown_programs():
    state = chat(incentives_chat.DEMO_STARTER, "What documents do I need?")
    message = last(state)
    assert "SMUD Charge@Home" in message.content
    assert "documents" in message.content
    assert message.block is None


def test_follow_up_amount_escapes_dollar_signs():
    state = chat(incentives_chat.DEMO_STARTER, "How much is it?")
    assert r"\$" in last(state).content


def test_llm_writes_intro_only_from_matches(fake_llm):
    fake_llm.replies.append("Charge@Home may fit your plans. SMUD makes the final call.")
    state = chat(incentives_chat.DEMO_STARTER)
    assert last(state).content.startswith("Charge@Home may fit")
    sent = fake_llm.calls[0][1]["content"]
    assert "SMUD Charge@Home" in sent  # the matched programs are what the model sees


def test_llm_failure_falls_back_to_template(fake_llm):
    fake_llm.replies.append(llm.LLMError("boom"))
    state = chat(incentives_chat.DEMO_STARTER)
    assert "may fit" in last(state).content
    assert last(state).block["programs"]


def test_escape_dollars():
    assert incentives_chat.escape_dollars(r"$100 to \$600") == r"\$100 to \$600"
