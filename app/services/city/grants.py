"""Grant facts and rules (RanchoGrant, doc 04 section 7). Plain Python: no Streamlit.

The rule: the AI never decides eligibility, deadlines or amounts (NFR-CITY-01).
- load_programs / get_program / cycle_status / days_left (CITY-402, CITY-407)
- questions, fill_from_text (CITY-403): eligibility questions and keyword rules from the data
- check_eligibility / rank_programs (CITY-404, CITY-405): pure functions, no AI
- build_grant_checklist / grant_checklist_markdown (CITY-406)
- write_draft / template_draft / draft_markdown (CITY-408, CITY-409), checked by the
  no-promise guard in llm.py (CITY-410)
"""

import json
import re
from datetime import date
from typing import Any

from app.models.city_grant import (
    CycleStatus,
    EligibilityResult,
    GrantProgram,
    GrantQuestion,
    RedFlag,
)
from app.services import llm
from app.services.city.contacts import (
    CONFIRM_LINE,
    contact,
    email_markdown,
    phone_markdown,
)
from app.services.city.waste import contains_phrase, normalize
from app.services.seed_data import load_json

GRANTS_FILE = "city/grants.json"
NOT_SURE = "not_sure"
SOMETHING_ELSE = "Something else"

# Badge per result: words, icon, theme color. Icon AND words, never color alone.
RESULT_BADGES: dict[str, tuple[str, str, str]] = {
    "likely_eligible": ("Likely eligible", "check_circle", "green"),
    "check_with_staff": ("Check with City staff", "help", "orange"),
    "likely_not_eligible": ("Likely not eligible", "cancel", "gray"),
}
RESULT_ORDER = ["likely_eligible", "check_with_staff", "likely_not_eligible"]
STATUS_BADGES: dict[str, tuple[str, str, str]] = {
    "open": ("Open now", "event_available", "green"),
    "upcoming": ("Opens soon", "event", "blue"),
    "closed": ("Closed", "event_busy", "gray"),
    "unknown": ("Check the dates", "schedule", "violet"),
}
DRAFT_LABEL = "Draft, review before submitting"


def md(text: str) -> str:
    """Data text is trusted, but "$" would turn into math in st.markdown."""
    return (text or "").replace("$", r"\$")


def friendly(day: date) -> str:
    """date(2026, 3, 13) -> "Mar 13, 2026"."""
    return f"{day:%b} {day.day}, {day.year}"


# ---------- Data (CITY-402) ----------


def grants_data() -> dict[str, Any]:
    return load_json(GRANTS_FILE)


def load_programs() -> list[GrantProgram]:
    return [GrantProgram.model_validate(raw) for raw in grants_data()["programs"]]


def get_program(program_id: str) -> GrantProgram | None:
    return next((p for p in load_programs() if p.id == program_id), None)


def about_lines(program_id: str) -> list[str]:
    """Short "About" text for the page expander (CITY-401 AC4), from the data."""
    program = get_program(program_id)
    if program is None:
        return []
    return [
        md(program.summary),
        f"**Who can apply:** {md(program.who_can_apply_text)}",
        f"**Funding areas:** {md(', '.join(program.grant_types))}",
        f"**How to apply:** {md(program.apply_how)}",
    ]


def cycle_status(program: GrantProgram, today: date) -> CycleStatus:
    """open, upcoming, closed or unknown. `today` is passed in so tests use fixed dates.

    The closing day itself still counts as open. A past cycle is never open (NFR-CITY-04).
    """
    cycle = program.cycle
    if cycle.closes and today > cycle.closes:
        return "closed"
    if cycle.opens and today < cycle.opens:
        return "upcoming"
    if cycle.opens and cycle.closes:
        return "open"
    return "unknown"


def days_left(program: GrantProgram, today: date) -> int | None:
    """Days until the cycle closes (0 on the closing day), or None when it isn't open."""
    if cycle_status(program, today) != "open" or program.cycle.closes is None:
        return None
    return (program.cycle.closes - today).days


# ---------- Questions (CITY-403) ----------


def questions() -> list[GrantQuestion]:
    return [GrantQuestion.model_validate(raw) for raw in grants_data()["questions"]]


def red_flags() -> list[RedFlag]:
    return [RedFlag.model_validate(raw) for raw in grants_data().get("red_flags", [])]


def question_chips(question: GrantQuestion) -> dict[str, str]:
    """Chip label -> value. "chips_from": "ceif.criteria" reads a program's criteria."""
    if not question.chips_from:
        return dict(question.chips)
    program_id, field = question.chips_from.split(".")
    program = get_program(program_id)
    values = list(getattr(program, field)) if program else []
    return {**{value: value for value in values}, SOMETHING_ELSE: SOMETHING_ELSE}


def answer_value(question: GrantQuestion, text: str) -> str | None:
    """A chip label or value (or the same words typed) -> the stored value, else None."""
    wanted = normalize(text)
    if wanted in ("not sure", "skip", "i don t know"):
        return NOT_SURE
    for label, value in question_chips(question).items():
        if wanted in (normalize(label), normalize(value)):
            return value
    return None


AMOUNT_PATTERN = re.compile(r"\$\s*(\d[\d,]*)|(\d[\d,]*)\s*dollars", re.IGNORECASE)


def _amount_bucket(question: GrantQuestion, text: str) -> str | None:
    """ "$3,000" -> the first amount chip whose top covers it (None top = no limit)."""
    match = AMOUNT_PATTERN.search(text)
    if not match:
        return None
    amount = int((match.group(1) or match.group(2)).replace(",", ""))
    for value, top in question.amount_top.items():
        if top is None or amount <= top:
            return value
    return None


def _keyword_value(question: GrantQuestion, text: str) -> str | None:
    """The value whose keyword phrase appears in the text; the longest phrase wins."""
    best, best_length = None, 0
    for value, phrases in question.keywords.items():
        for phrase in phrases:
            if len(phrase) > best_length and contains_phrase(text, phrase):
                best, best_length = value, len(phrase)
    return best


def fill_from_text(text: str, answers: dict[str, str]) -> dict[str, str]:
    """Answers found in one typed sentence, for questions not answered yet (AC3).

    Simple keyword rules from grants.json; no AI. Returns only the NEW answers.
    """
    found: dict[str, str] = {}
    for question in questions():
        if question.id in answers:
            continue
        value = (
            _amount_bucket(question, text)
            if question.amount_top
            else _keyword_value(question, text)
        )
        if value is not None:
            found[question.id] = value
    return found


def next_question(answers: dict[str, str]) -> GrantQuestion | None:
    """The first question without an answer; never asks twice (AC4)."""
    return next((q for q in questions() if q.id not in answers), None)


def answers_complete(answers: dict[str, str]) -> bool:
    return next_question(answers) is None


# ---------- Eligibility (CITY-404, CITY-405) ----------


def _amount_top(answers: dict[str, str]) -> tuple[bool, int | None]:
    """(known, top) for the amount answer. top None with known True = "over the last chip"."""
    question = next((q for q in questions() if q.amount_top), None)
    value = answers.get("amount")
    if question is None or value is None or value == NOT_SURE:
        return False, None
    return value in question.amount_top, question.amount_top.get(value)


def _purpose_applies(program: GrantProgram) -> bool:
    """The purpose question uses one program's criteria (e.g. "ceif.criteria")."""
    question = next((q for q in questions() if q.id == "purpose"), None)
    return bool(question and question.chips_from.split(".")[0] == program.id)


def check_eligibility(
    program: GrantProgram, answers: dict[str, str], typed_text: str = ""
) -> EligibilityResult:
    """Preliminary eligibility from the program's data. Pure function, never the AI.

    typed_text: everything the user typed, checked against the red-flag keywords.
    A hard "no" needs a clear rule; "not sure", "partly", amounts above a program's
    maximum and red flags give "check with staff" (AC3).
    """
    hard_no: list[str] = []
    check: list[str] = []
    good: list[str] = []

    org = answers.get("org_type")
    if org in (None, NOT_SURE):
        check.append("Tell City staff what kind of group you are.")
    elif org in program.who_can_apply:
        good.append("Your type of group can apply.")
    else:
        hard_no.append(f"This program is for: {program.who_can_apply_text}")

    benefits = answers.get("benefits_rc")
    if program.must_benefit_rancho_cordova:
        if benefits == "no":
            hard_no.append("The project must benefit Rancho Cordova.")
        elif benefits == "yes":
            good.append("It benefits Rancho Cordova.")
        else:
            check.append("Only part of the project may serve Rancho Cordova; ask if that's enough.")

    free = answers.get("free_and_open")
    if program.must_be_free_and_open:
        if free == "no":
            hard_no.append(
                "It only funds one-time projects or events that are free and open to the public."
            )
        elif free == "yes":
            good.append("It's free and open to the public.")
        else:
            check.append(
                "It must be a one-time project or event that is free and open to the public."
            )

    purpose = answers.get("purpose")
    if _purpose_applies(program) and purpose:
        if purpose in program.criteria:
            good.append(f"It fits a funding area: {purpose}.")
        else:
            check.append(f"It funds these areas: {', '.join(program.criteria)}.")

    known, top = _amount_top(answers)
    if program.amount_max is not None and known and (top is None or top > program.amount_max):
        check.append(f"You may need more than it gives. {program.amount_note}")
        others = [p.name for p in load_programs() if p.amount_max is None and p.id != program.id]
        if others:
            check.append(f"Programs with no stated maximum may fit better: {', '.join(others)}.")

    for flag in red_flags():
        if any(contains_phrase(typed_text, word) for word in flag.keywords):
            check.append(flag.reason)

    if program.needs_staff_review:
        rules = "City staff decide if a project meets the program's rules."
        check.append(f"{rules} {program.who_can_apply_text}")

    if hard_no:
        return EligibilityResult(
            program_id=program.id, result="likely_not_eligible", reasons=hard_no
        )
    if check:
        return EligibilityResult(program_id=program.id, result="check_with_staff", reasons=check)
    return EligibilityResult(program_id=program.id, result="likely_eligible", reasons=good)


def rank_programs(
    answers: dict[str, str], typed_text: str = ""
) -> list[tuple[GrantProgram, EligibilityResult]]:
    """Every program, best first: likely eligible, check with staff, then not eligible."""
    results = [(p, check_eligibility(p, answers, typed_text)) for p in load_programs()]
    # sorted() keeps the data's order inside each group.
    return sorted(results, key=lambda pair: RESULT_ORDER.index(pair[1].result))


def contact_lines(program: GrantProgram) -> list[str]:
    """The program's contact: name, phone link, email link (when the data has them)."""
    person = contact(program.contact_key)
    parts = [f"**Questions?** {md(person['name'])}"]
    if person.get("phone"):
        parts.append(f":material/call: {phone_markdown(person['phone'])}")
    if person.get("email"):
        parts.append(f":material/mail: {email_markdown(person['email'])}")
    return [" · ".join(parts)]


def status_text(program: GrantProgram, today: date) -> str:
    """One plain line about the cycle (CITY-407 AC1)."""
    cycle = program.cycle
    status = cycle_status(program, today)
    if status == "open" and cycle.closes:
        left = days_left(program, today)
        when = "Closes today." if left == 0 else f"{left} days left."
        return f"Open now. Closes on {friendly(cycle.closes)}: {when}"
    if status == "upcoming" and cycle.opens:
        closes = f" Closes on {friendly(cycle.closes)}." if cycle.closes else ""
        return f"Opens on {friendly(cycle.opens)}.{closes}"
    if status == "closed" and cycle.closes:
        return (
            f"The last cycle ({cycle.label}) closed on {friendly(cycle.closes)}. "
            f"{cycle.pattern} Check the City page for the next one."
        )
    return f"{cycle.label}: {cycle.pattern}"


def program_row(program: GrantProgram, result: EligibilityResult, today: date) -> dict[str, Any]:
    """One row of the matching programs list (CITY-405 AC2)."""
    label, icon, color = RESULT_BADGES[result.result]
    lines = [md(program.summary)]
    if program.fit_note:
        lines.append(f"*{md(program.fit_note)}*")
    lines.append(f"**Amount:** {md(program.amount_note)}")
    lines.append(f"**Dates:** {md(status_text(program, today))}")
    lines += [f"- {md(reason)}" for reason in result.reasons]
    return {
        "id": program.id,
        "name": program.name,
        "badge": label,
        "icon": icon,
        "color": color,
        "result": result.result,
        "lines": lines,
        "links": [("Official page", program.source_url)],
    }


def programs_block(
    answers: dict[str, str], typed_text: str, today: date, block_id: int
) -> dict[str, Any]:
    rows = [program_row(p, r, today) for p, r in rank_programs(answers, typed_text)]
    return {"type": "grant_programs", "id": block_id, "rows": rows, "confirm": CONFIRM_LINE}


def eligibility_block(
    program: GrantProgram, answers: dict[str, str], typed_text: str, today: date, block_id: int
) -> dict[str, Any]:
    """The result card for one program (CITY-404 AC4)."""
    result = check_eligibility(program, answers, typed_text)
    row = program_row(program, result, today)
    lines = [*row["lines"], *contact_lines(program), f"*{CONFIRM_LINE}*"]
    return {**row, "type": "grant_result", "block_id": block_id, "lines": lines}


def overview_block(program: GrantProgram, today: date, block_id: int) -> dict[str, Any]:
    """A program picked before answering the questions: facts only, no eligibility badge."""
    label, icon, color = STATUS_BADGES[cycle_status(program, today)]
    lines = [
        md(program.summary),
        f"**Who can apply:** {md(program.who_can_apply_text)}",
        f"**Amount:** {md(program.amount_note)}",
        f"**Dates:** {md(status_text(program, today))}",
        *contact_lines(program),
        f"*{CONFIRM_LINE}*",
    ]
    return {
        "type": "grant_result",
        "block_id": block_id,
        "id": program.id,
        "name": program.name,
        "badge": label,
        "icon": icon,
        "color": color,
        "lines": lines,
        "links": [("Official page", program.source_url)],
    }


# ---------- Deadlines and reporting (CITY-407) ----------


def deadlines_block(program: GrantProgram, today: date, block_id: int) -> dict[str, Any]:
    status = cycle_status(program, today)
    label, icon, color = STATUS_BADGES[status]
    if status == "unknown" and program.cycle.label:
        label = program.cycle.label  # e.g. "Rolling"
    cycle = program.cycle
    lines = [md(status_text(program, today))]
    if cycle.early_deadline_note:
        lines.append(f"**Earlier deadline:** {md(cycle.early_deadline_note)}")
    if cycle.decision_note:
        lines.append(f"**After you apply:** {md(cycle.decision_note)}")
    if program.reporting:
        lines.append("**If you get a grant, you report back:**")
        lines += [f"- {md(item)}" for item in program.reporting]
    lines.append(f"*{CONFIRM_LINE}*")
    links = [(link.name, link.url) for link in program.links if "Reporting" in link.name]
    links.append(("Official page", program.source_url))
    return {
        "type": "grant_deadlines",
        "id": block_id,
        "name": program.name,
        "badge": label,
        "icon": icon,
        "color": color,
        "lines": lines,
        "links": links,
        "last_updated": str(grants_data()["last_updated"]),
    }


# ---------- Checklist (CITY-406) ----------


def build_grant_checklist(program: GrantProgram) -> list[str]:
    """Documents, then steps, from the data. Pure function."""
    items = list(program.documents)
    items += [step for step in program.steps if step not in items]
    return items


def _how_to_submit(program: GrantProgram) -> list[str]:
    lines = [f"How to apply: {program.apply_how}"]
    if program.portal_url:
        lines.append(f"Apply online: {program.portal_url}")
    if program.application_email:
        lines.append(f"Send your application to: {program.application_email}")
    return lines


def _contact_text(program: GrantProgram) -> str:
    person = contact(program.contact_key)
    details = [value for value in (person.get("phone"), person.get("email")) if value]
    return f"{person['name']}: {', '.join(details)}"


def grant_checklist_markdown(program: GrantProgram, items: list[str], today: date) -> str:
    lines = [
        f"# Grant checklist: {program.name}",
        "",
        f"Made on {today:%B} {today.day}, {today.year} with the Civic App Grant navigator.",
        "",
        *[f"- [ ] {item}" for item in items],
        "",
        *_how_to_submit(program),
        f"Contact: {_contact_text(program)}",
        f"Official page: {program.source_url}",
        "",
        CONFIRM_LINE,
        "",
    ]
    return "\n".join(lines)


def checklist_block(program: GrantProgram, today: date, block_id: int) -> dict[str, Any]:
    items = build_grant_checklist(program)
    return {
        "type": "grant_checklist",
        "id": block_id,
        "items": items,
        "file_name": f"grant-checklist-{program.id.replace('_', '-')}.md",
        "markdown": grant_checklist_markdown(program, items, today),
    }


# ---------- Draft proposal (CITY-408, CITY-409, CITY-410) ----------

# The four short questions, asked one per turn (CITY-408 AC1).
DRAFT_QUESTIONS: list[tuple[str, str]] = [
    ("project_name", "What's the name of your project?"),
    ("who_helps", "Who will it help?"),
    ("activities", "What will you do?"),
    ("budget", 'How will you spend the money? Add amounts if you know them, or say "not sure".'),
]
DRAFT_HEADINGS = [
    "Summary",
    "Community need",
    "Project plan",
    "Budget overview",
    "How we'll measure success",
]
DRAFT_PROMPT = (
    "You help a community group write a FIRST DRAFT of a grant proposal for a City of "
    "Rancho Cordova program. Use ONLY the group's answers and the program categories in the "
    "JSON. Write these Markdown headings in this order: {headings}. "
    "Never invent numbers, dollar amounts, dates, partners, names or results. If the group "
    "gave no amount, write that the budget details will be added. Never say the project will "
    "be funded, approved or awarded. Plain, friendly words suitable for all ages. "
    "Keep it under {limit} words."
)


def draft_facts(program: GrantProgram, answers: dict[str, str]) -> dict[str, Any]:
    """The ONLY facts the draft call gets: program name and categories, and the answers."""
    return {
        "program": program.name,
        "program_categories": [*program.grant_types, *program.criteria],
        "answers": {key: answers.get(key, "") for key, _ in DRAFT_QUESTIONS},
    }


def template_draft(program: GrantProgram, answers: dict[str, str]) -> str:
    """A rule-based draft from the user's own words: used without a key, or when the
    AI's draft fails the guard (CITY-410 AC2)."""
    name = answers.get("project_name") or "Our project"
    who = answers.get("who_helps") or "people in Rancho Cordova"
    plan = answers.get("activities") or "Describe the main activities here."
    budget = answers.get("budget") or "Budget details will be added."
    return "\n\n".join(
        [
            f"## Summary\n{name} is a proposal for the {program.name}. It will help {who}.",
            f"## Community need\nExplain why {who} need this project in Rancho Cordova.",
            f"## Project plan\n{plan}",
            f"## Budget overview\n{budget}",
            "## How we'll measure success\nAdd how you will count results, for example "
            "how many people take part.",
        ]
    )


def draft_is_safe(text: str, facts: str) -> bool:
    """CITY-410: no promise of funding, and every $ amount and date comes from the facts."""
    return not llm.makes_grant_claim(text) and not llm.unsupported_facts(text, facts)


def write_draft(
    program: GrantProgram, answers: dict[str, str], *, shorter: bool = False
) -> tuple[str, bool]:
    """(draft text, written_by_ai). One LLM call; the template when it can't be used."""
    facts = json.dumps(draft_facts(program, answers))
    if not llm.is_configured():
        return template_draft(program, answers), False
    prompt = DRAFT_PROMPT.format(
        headings=", ".join(f"## {h}" for h in DRAFT_HEADINGS), limit=300 if shorter else 450
    )
    try:
        text = llm.complete_text(prompt, facts, temperature=0.5)
    except llm.LLMError:
        return template_draft(program, answers), False
    if not text or not draft_is_safe(text, facts):
        return template_draft(program, answers), False
    return text, True


def draft_markdown(program: GrantProgram, project_name: str, text: str, today: date) -> str:
    """The downloadable draft: the (edited) text plus program, contact and confirm line."""
    title = project_name or "Our project"
    lines = [
        f"# Proposal draft: {title}",
        "",
        f"Program: {program.name}",
        f"Made on {today:%B} {today.day}, {today.year} with the Civic App Grant navigator.",
        "",
        f"**{DRAFT_LABEL}.**",
        "",
        text.strip(),
        "",
        "---",
        "",
        *_how_to_submit(program),
        f"Contact: {_contact_text(program)}",
        "",
        CONFIRM_LINE,
        "",
    ]
    return "\n".join(lines)


def draft_block(
    program: GrantProgram, answers: dict[str, str], text: str, from_ai: bool, block_id: int
) -> dict[str, Any]:
    note = "" if from_ai else "I made this outline from your own answers. Fill in the gaps."
    return {
        "type": "grant_draft",
        "id": block_id,
        "label": DRAFT_LABEL,
        "note": note,
        "text": text,
        "program_id": program.id,
        "project_name": answers.get("project_name", ""),
        "file_name": f"proposal-draft-{program.id.replace('_', '-')}.md",
    }
