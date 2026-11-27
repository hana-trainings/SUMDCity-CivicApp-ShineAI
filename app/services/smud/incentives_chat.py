"""Incentive Finder chat (SMUD-401, SMUD-402). Plain Python: no Streamlit here.

Flow, with as few questions as possible:
1. Read equipment, applicant, fuel, location and income hints from every message.
2. Outside SMUD territory -> a soft message and the official address lookup. No results.
3. No equipment yet -> ask "What are you planning?" with equipment chips.
4. Fuel matters for that equipment and we don't know it -> ask once (with "Not sure").
5. Otherwise show results: catalog programs (rule-based) + live smud.org hits.
   Applicant defaults to homeowner; the reply says so and offers chips to change it.
6. After results, questions are answered ONLY from the programs already shown.

Catalog matching works without OpenAI. When OpenAI is set up it only rewrites the short
intro / follow-up answer from the programs we pass it (NFR-LLM-03).
"""

import json
from typing import Any

from app.models.chat import ChatState, Choice, chips
from app.models.smud_incentives import IncentiveMatch, IncentiveQuery
from app.services import llm
from app.services.seed_data import load_json
from app.services.smud import incentive_intent as intent
from app.services.smud.incentives import (
    DISCLAIMER,
    PURCHASE_WARNING,
    find_incentives,
    fuel_matters,
    income_programs_exist,
)
from app.services.smud.smud_search import SmudSearchError, search_results_url, search_smud
from app.services.territory import official_lookup_url
from app.utils.log import get_logger

logger = get_logger(__name__)

DEMO_STARTER = "EV charger incentive — I'm a homeowner in Folsom."
INTENT_FIELDS = (
    "equipment_type",
    "applicant_type",
    "current_fuel",
    "in_smud_territory",
    "income_qualified",
    "already_purchased",
)

EQUIPMENT_CHIPS = chips(
    "EV charger",
    "Electric car",
    "Heat pump water heater",
    "Heat pump heating and cooling",
    "Home appliances",
    "Smart thermostat",
)
APPLICANT_CHIPS = chips("Homeowner", "Renter", "Landlord", "Business")
FUEL_CHIPS = chips("Gas", "Propane", "Electric", "Not sure")
INCOME_TEXT = "I may qualify for income-based help"
INCOME_CHIP = Choice(label=INCOME_TEXT, value=INCOME_TEXT)
IN_TERRITORY_CHIP = Choice(label="I'm a SMUD customer", value="I'm in SMUD territory")

EXPLAIN_PROMPT = (
    "You help SMUD customers understand rebate programs. Use ONLY the programs in the JSON. "
    "Never invent amounts, dates or eligibility rules. Never say the customer is approved or "
    "eligible: say programs 'may fit' and that SMUD decides. Write 2-3 short, friendly "
    "sentences for a general audience. No lists, no links."
)
FOLLOWUP_PROMPT = (
    "You answer a SMUD customer's question about rebate programs already shown to them. "
    "Use ONLY facts in the JSON. If the answer is not there, say so and suggest the "
    "program's official page. Never invent amounts, dates or eligibility; never promise "
    "approval. Keep it under 80 words, friendly and plain."
)


def escape_dollars(text: str) -> str:
    """Streamlit markdown reads "$...$" as math, so "$100 to $600" must be escaped."""
    return text.replace(r"\$", "$").replace("$", r"\$")


def start() -> ChatState:
    state = ChatState()
    state.add_assistant(
        "Hi! I can find SMUD rebates that may fit your project. "
        "What are you planning to buy or upgrade?",
        choices=[Choice(label=DEMO_STARTER, value=DEMO_STARTER), *EQUIPMENT_CHIPS],
    )
    state.step = "equipment"
    return state


def _merge(fields: dict[str, Any], found: dict[str, Any]) -> bool:
    """Copy newly found values into fields. Returns True if anything changed."""
    changed = False
    for key, value in found.items():
        if key in INTENT_FIELDS and fields.get(key) != value:
            fields[key] = value
            changed = True
    return changed


def respond(state: ChatState, text: str) -> None:
    found = intent.extract_from_text(text)
    if state.step == "fuel" and "current_fuel" not in found and intent.is_unsure(text):
        found["current_fuel"] = "any"
    wants_results = intent.user_wants_immediate_results(text)
    if state.step == "equipment" and "equipment_type" not in found and wants_results:
        guess = intent.infer_equipment_fallback(text)
        if guess:
            found["equipment_type"] = guess
    changed = _merge(state.fields, found)

    if state.fields.get("in_smud_territory") is False:
        _out_of_territory(state)
        return
    if not state.fields.get("equipment_type"):
        _ask_equipment(state, retry=state.step == "equipment")
        return
    if state.status == "reported" and not changed:
        _answer_followup(state, text)
        return
    equipment = state.fields["equipment_type"]
    if "current_fuel" not in state.fields and fuel_matters(equipment):
        state.step = "fuel"
        state.add_assistant(
            f"Got it, {intent.equipment_label(equipment)}. "
            "What does your current system run on?",
            choices=FUEL_CHIPS,
        )
        return
    _show_results(state)


def _ask_equipment(state: ChatState, *, retry: bool) -> None:
    state.step = "equipment"
    text = (
        "I didn't catch the project. Is it one of these, or something else?"
        if retry
        else "What are you planning to buy or upgrade?"
    )
    state.add_assistant(text, choices=EQUIPMENT_CHIPS)


def _out_of_territory(state: ChatState) -> None:
    """Soft message, no programs and no approval claims (SMUD-401 AC5)."""
    state.step = "territory"
    state.data.pop("matches", None)
    state.add_assistant(
        "That location doesn't look like it's in SMUD's service area, so SMUD rebates "
        "probably won't apply there. Your utility bill shows who serves you, or you can "
        f"[check your address on SMUD's site]({official_lookup_url()}). "
        "Are you a SMUD customer?",
        choices=[IN_TERRITORY_CHIP],
    )


def build_query(fields: dict[str, Any]) -> IncentiveQuery:
    """Fields + defaults -> a validated query (enums are checked by Pydantic)."""
    applicant = str(fields.get("applicant_type", "homeowner"))
    return IncentiveQuery(
        equipment_type=intent.equipment_for_applicant(str(fields["equipment_type"]), applicant),
        applicant_type=applicant,
        current_fuel=fields.get("current_fuel", "any"),
        in_smud_territory=fields.get("in_smud_territory", True),
        income_qualified=fields.get("income_qualified", False),
        already_purchased=fields.get("already_purchased", False),
    )


def live_hits(fields: dict[str, Any]) -> tuple[list[dict[str, str]], str]:
    """smud.org hits for the project, and a status: "ok", "empty" or "unavailable"."""
    query = intent.build_search_query(fields)
    try:
        hits = search_smud(query, fallback_queries=intent.search_fallback_queries(fields))
    except SmudSearchError:
        return [], "unavailable"
    return [hit.model_dump() for hit in hits], ("ok" if hits else "empty")


def _show_results(state: ChatState) -> None:
    fields = state.fields
    query = build_query(fields)
    matches = find_incentives(query)
    hits, live_status = live_hits(fields)
    state.step = "results"
    state.status = "reported"
    state.data["matches"] = [m.model_dump() for m in matches]

    if matches:
        text = _explain(matches, query)
    else:
        text = (
            "I didn't find a program in our list for "
            f"{intent.equipment_label(query.equipment_type.value)}. "
            "Try the **Incentive live search** page, or see the smud.org pages below."
        )
    if "applicant_type" not in fields:
        text += " I assumed you're a homeowner; tap a chip if that's not right."
    if live_status == "unavailable":
        text += " Live results from smud.org are unavailable right now."

    state.add_assistant(
        text,
        choices=_result_chips(fields, query.equipment_type.value),
        block={
            "type": "incentive_results",
            "id": len(state.messages),  # makes widget keys unique per results message
            "programs": state.data["matches"],
            "hits": hits,
            "live_status": live_status,
            "results_url": search_results_url(intent.build_search_query(fields)),
            "rebates_url": load_json("smud/metadata.json")["urls"]["rebates_home"],
            "disclaimer": f"{DISCLAIMER} {PURCHASE_WARNING}",
        },
    )


def _result_chips(fields: dict[str, Any], equipment: str) -> list[Choice]:
    """One helpful next step: who you are, or whether income-based help applies."""
    if "applicant_type" not in fields:
        return APPLICANT_CHIPS
    if "income_qualified" not in fields and income_programs_exist(equipment):
        return [INCOME_CHIP]
    return []


def _templated_intro(matches: list[IncentiveMatch], query: IncentiveQuery) -> str:
    count = len(matches)
    plural = "program" if count == 1 else "programs"
    return (
        f"Here {'is' if count == 1 else 'are'} {count} SMUD {plural} that may fit a "
        f"{query.applicant_type.value} looking at "
        f"{intent.equipment_label(query.equipment_type.value)}. "
        f"The best match is **{matches[0].name}**. Eligibility is preliminary: SMUD decides."
    )


def _programs_json(matches: list[dict[str, Any]]) -> str:
    keys = ("name", "incentive_min", "incentive_max", "eligibility", "deadline")
    keys += ("required_documents", "contractor_required", "application_steps")
    return json.dumps([{k: m.get(k) for k in keys} for m in matches[:5]])


def _explain(matches: list[IncentiveMatch], query: IncentiveQuery) -> str:
    """Short intro: the LLM if configured (facts only from matches), else a template."""
    template = _templated_intro(matches, query)
    if not llm.is_configured():
        return template
    try:
        prompt = (
            f"Customer: {query.applicant_type.value}, project: {query.equipment_type.value}.\n"
            f"Programs (best first): {_programs_json([m.model_dump() for m in matches])}"
        )
        reply = llm.complete_text(EXPLAIN_PROMPT, prompt, forbid_claims=True)
    except llm.LLMError:
        return template
    return escape_dollars(reply) if reply else template


def _answer_followup(state: ChatState, text: str) -> None:
    matches: list[dict[str, Any]] = state.data.get("matches", [])
    if not matches:
        state.add_assistant(
            "I don't have programs to talk about yet. What project should I look up?",
            choices=EQUIPMENT_CHIPS,
        )
        return
    answer = _rule_followup(matches, text)
    if llm.is_configured():
        try:
            reply = llm.complete_text(
                FOLLOWUP_PROMPT,
                f"Programs: {_programs_json(matches)}\nQuestion: {text}",
                forbid_claims=True,
            )
            answer = escape_dollars(reply) if reply else answer
        except llm.LLMError:
            logger.info("Follow-up answered by rules: the assistant was unavailable")
    state.add_assistant(answer)


def _pick_program(matches: list[dict[str, Any]], text: str) -> dict[str, Any]:
    """The program the question names, or the best match."""
    lower = text.lower()
    for match in matches:
        if match["name"].lower() in lower:
            return match
    return matches[0]


def _rule_followup(matches: list[dict[str, Any]], text: str) -> str:
    """Answer common questions from the shown programs without OpenAI."""
    program = _pick_program(matches, text)
    name = program["name"]
    lower = text.lower()
    if "document" in lower or "paper" in lower or "need to send" in lower:
        docs = ", ".join(program["required_documents"]) or "none listed"
        return f"For **{name}**, the documents listed are: {docs}."
    if "deadline" in lower or "when" in lower or "expire" in lower:
        return f"The deadline listed for **{name}** is {program['deadline'] or 'not listed'}."
    if "contractor" in lower:
        needed = "needs" if program["contractor_required"] else "doesn't need"
        return f"**{name}** {needed} a participating contractor, based on our data."
    if "how much" in lower or "amount" in lower or "money" in lower:
        return f"**{name}**: {_amount_text(program)}. Final amounts are set by SMUD."
    if "apply" in lower or "step" in lower or "how do" in lower:
        steps = "; ".join(program["application_steps"]) or "see the official page"
        return f"To apply for **{name}**: {steps}."
    return (
        "Open **How to apply** on each program card for the steps, documents and deadline, "
        "or use the **Official page** button for SMUD's latest details."
    )


def _amount_text(program: dict[str, Any]) -> str:
    low, high = program["incentive_min"], program["incentive_max"]
    if not high:
        return "a free resource (no rebate amount)"
    if low == high:
        return f"\\${high:,.0f}"
    return f"\\${low:,.0f} to \\${high:,.0f}"
