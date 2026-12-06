"""Permit facts and rules (RanchoPermit, doc 04 section 6). Plain Python: no Streamlit.

The rule: the AI suggests, our data decides (doc 04 section 1).
- load_catalog / get_project / list_projects (CITY-302): typed data from permits.json.
- match_project (CITY-303): name and aliases, no AI.
- ai_pick_project (CITY-304): one LLM call that may only choose a project id from the data.
- decide_permit (CITY-305): the result, decided in Python from the user's chip answers.
- answer_block (CITY-306), build_checklist / checklist_markdown (CITY-307),
  followup_answer (CITY-309), contact_block (CITY-310).
"""

import json
from datetime import date
from typing import Any

from pydantic import ValidationError

from app.models.city_permit import Outcome, PermitCatalog, PermitProject, PermitShared
from app.services import llm
from app.services.city.contacts import (
    CONFIRM_LINE,
    contact,
    email_markdown,
    link,
    phone_markdown,
)
from app.services.city.waste import contains_phrase, normalize
from app.services.seed_data import load_json

PERMITS_FILE = "city/permits.json"

# Badge per outcome: words (always "Likely" or "Depends", CITY-308 AC3), icon, theme color.
BADGES: dict[str, tuple[str, str, str]] = {
    "yes": ("Permit likely required", "assignment_late", "orange"),
    "no": ("Likely no permit", "check_circle", "green"),
    "depends": ("Depends, check with the City", "help", "gray"),
}
CALIFORNIA_NOTE = "This is a general California rule; the City may differ."
NOT_SURE = "not sure"


class PermitDataError(Exception):
    """permits.json has a value the app can't use. The message names the project."""


# ---------- Data (CITY-302) ----------


def parse_catalog(data: dict[str, Any]) -> PermitCatalog:
    """Check every project on its own first, so an error names the broken project."""
    for raw in data.get("projects", []):
        try:
            PermitProject.model_validate(raw)
        except ValidationError as error:
            problem = error.errors()[0]
            where = ".".join(str(part) for part in problem["loc"])
            raise PermitDataError(
                f"Project '{raw.get('id', '?')}' in permits.json is not valid: "
                f"{where}: {problem['msg']}"
            ) from error
    try:
        return PermitCatalog.model_validate(data)
    except ValidationError as error:
        raise PermitDataError(f"permits.json is not valid: {error.errors()[0]['msg']}") from error


def load_catalog() -> PermitCatalog:
    return parse_catalog(load_json(PERMITS_FILE))


def list_projects() -> list[PermitProject]:
    return load_catalog().projects


def get_project(project_id: str) -> PermitProject | None:
    return next((p for p in list_projects() if p.id == project_id), None)


def shared() -> PermitShared:
    return load_catalog().shared


# ---------- Matching (CITY-303, CITY-304) ----------


def match_project(text: str) -> list[PermitProject]:
    """Projects named in the text by name or alias (case-insensitive, whole words).

    Returns [] (none), one project, or several (the chat then asks "Did you mean...?").
    """
    return [p for p in list_projects() if any(contains_phrase(text, w) for w in p.words)]


PICK_PROMPT = (
    "You match a Rancho Cordova resident's home project to ONE project id from a list. "
    "Reply with JSON only: {{\"project_id\": \"<id>\"}}. Use \"unknown\" if the project is "
    "not clearly one of these. Never answer the permit question yourself.\n"
    "Projects (id: name, other words):\n{projects}"
)


def ai_pick_project(text: str) -> str | None:
    """One LLM call that picks a project id from the data, or None (CITY-304).

    Server-side validation wins (NFR-LLM-02): an id that is not in the data counts as
    unknown. No key, or any error, also gives None, so the chat uses the "none" path.
    """
    if not llm.is_configured():
        return None
    projects = list_projects()
    listing = "\n".join(f"- {p.id}: {p.name} ({', '.join(p.aliases)})" for p in projects)
    try:
        reply = llm.chat_json(
            PICK_PROMPT.format(projects=listing), [{"role": "user", "content": text}]
        )
    except llm.LLMError:
        return None
    picked = str(reply.get("project_id", "")).strip()
    return picked if picked in {p.id for p in projects} else None


# ---------- Questions and the result (CITY-305) ----------


def outcome_for_chip(project: PermitProject, question_id: str, answer: str) -> Outcome | None:
    """The outcome for a chip label (or the same words typed), or None if it doesn't fit.

    "Not sure" always gives "depends", whatever the data says (CITY-305 AC3).
    """
    if normalize(answer) == normalize(NOT_SURE):
        return "depends"
    question = next((q for q in project.questions if q.id == question_id), None)
    if question is None:
        return None
    for label, outcome in question.chips.items():
        if normalize(answer) in (normalize(label), normalize(outcome)):
            return outcome
    return None


def decide_permit(project: PermitProject, answers: dict[str, str]) -> Outcome:
    """The result from the data and the user's answers. Pure function, no AI.

    - yes/no projects: the data's value; questions are skipped (AC4).
    - depends projects: any "yes" answer -> yes; every question answered "no" -> no;
      anything else (not sure, unanswered, no questions) -> depends.
    """
    if project.permit_required != "depends":
        return project.permit_required
    results = [answers.get(q.id, "depends") for q in project.questions]
    if "yes" in results:
        return "yes"
    if results and all(result == "no" for result in results):
        return "no"
    return "depends"


# ---------- Answer card (CITY-306) ----------


def contact_line() -> str:
    """Permit Services phone and email from city_contacts.json."""
    services = contact(shared().contact_key)
    return (
        f"**Questions?** {services['name']}: :material/call: {phone_markdown(services['phone'])} "
        f"· :material/mail: {email_markdown(services['email'])}"
    )


def _result_sentence(project: PermitProject, outcome: Outcome) -> str:
    if outcome == "yes":
        return "From the City's information and your answers, this project likely needs a permit."
    if outcome == "no":
        return (
            "From your answers, this project may not need a building permit. "
            "Other City rules can still apply."
        )
    return "I can't tell from the information I have. Permit Services can tell you for sure."


def answer_lines(project: PermitProject, outcome: Outcome) -> list[str]:
    """The card's lines, from the data only. No fees, ever (AC4)."""
    info = shared()
    lines = [project.summary, _result_sentence(project, outcome)]
    if project.exempt_when:
        lines.append(f"**City rule:** {project.exempt_when}")
    if project.permit_type:
        lines.append(f"**Permit type:** {project.permit_type}")
    lines.append(f"**How to apply:** {info.apply_how}")
    if project.notes:
        lines.append(f"**Good to know:** {project.notes}")
    if project.rule_source == "california_code":
        lines.append(f"*{CALIFORNIA_NOTE}*")
    lines.append(contact_line())
    lines.append(f"*{CONFIRM_LINE}*")
    return lines


def answer_links(project: PermitProject) -> list[tuple[str, str]]:
    """Forms as link buttons, then Rancho Cordova Online and the official source."""
    links = [(form.name, form.url) for form in project.forms]
    links.append(("Rancho Cordova Online", shared().apply_url))
    links.append(("Official source", project.source_url))
    return links


def answer_block(project: PermitProject, outcome: Outcome, block_id: int) -> dict[str, Any]:
    label, icon, color = BADGES[outcome]
    return {
        "type": "permit_answer",
        "id": block_id,  # keeps widget keys unique per message
        "title": project.name,
        "badge": label,
        "icon": icon,
        "color": color,
        "lines": answer_lines(project, outcome),
        "links": answer_links(project),
    }


# ---------- Checklist (CITY-307) ----------


def build_checklist(
    project: PermitProject, answers: dict[str, str], outcome: Outcome
) -> list[str]:
    """Documents + forms + apply steps + items added by the user's answers. Pure function."""
    items = list(project.documents)
    for question in project.questions:
        if answers.get(question.id) == "yes":
            items += [line for line in question.checklist_if_yes if line not in items]
    items += [f"Read the form: {form.name}" for form in project.forms]
    if outcome == "depends":
        items.append("Ask Permit Services if your project needs a permit")
    items.append("Create an account and apply in Rancho Cordova Online")
    items.append("Upload your documents and schedule inspections in Rancho Cordova Online")
    return items


def checklist_markdown(
    project: PermitProject, items: list[str], outcome: Outcome, today: date
) -> str:
    """The downloadable checklist: title, date, result, items, contact and the confirm line."""
    services = contact(shared().contact_key)
    lines = [
        f"# Permit checklist: {project.name}",
        "",
        f"Made on {today:%B} {today.day}, {today.year} with the Civic App Permit helper.",
        "",
        f"**Result:** {BADGES[outcome][0]}",
        "",
        *[f"- [ ] {item}" for item in items],
        "",
        f"Apply online: {shared().apply_url}",
        f"{services['name']}: {services['phone']}, {services['email']}",
        "",
        CONFIRM_LINE,
        "",
    ]
    return "\n".join(lines)


def checklist_file_name(project: PermitProject) -> str:
    return f"permit-checklist-{project.id.replace('_', '-')}.md"


def checklist_block(
    project: PermitProject, answers: dict[str, str], outcome: Outcome, block_id: int, today: date
) -> dict[str, Any]:
    items = build_checklist(project, answers, outcome)
    return {
        "type": "permit_checklist",
        "id": block_id,
        "items": items,
        "file_name": checklist_file_name(project),
        "markdown": checklist_markdown(project, items, outcome, today),
    }


# ---------- Follow-up questions (CITY-309) ----------

FOLLOWUP_PROMPT = (
    "You answer a Rancho Cordova resident's question about ONE home project. "
    "Use ONLY the facts in the JSON the user sends. If the facts don't answer the question, "
    "set \"found\" to false. Never say a permit is not needed, approved or guaranteed. "
    "Never mention fees, prices or costs. Never invent dates, numbers or rules. "
    "Answer in 1 to 3 short, friendly sentences suitable for all ages. "
    "Reply with JSON only: {\"found\": true or false, \"answer\": \"...\"}"
)


def project_facts(project: PermitProject) -> dict[str, Any]:
    """The only facts the follow-up call may use: this project plus the shared rules."""
    info = shared()
    return {
        "project": project.model_dump(exclude={"source_url", "verified_on"}),
        "how_to_apply": info.apply_how,
        "permit_expires": info.permit_expires,
        "plan_review_time": info.plan_review_time,
        "own_plans": info.own_plans,
        "fire_review_note": info.fire_review_note,
        "maintenance_note": info.maintenance_note,
    }


def followup_answer(project: PermitProject, question: str) -> str | None:
    """A short answer grounded in the project's facts, or None.

    None means: no key, the call failed, the facts don't hold the answer, or the reply
    broke the no-guarantee guard (CITY-308). The chat then shows the contact card.
    """
    if not llm.is_configured():
        return None
    facts = json.dumps(project_facts(project))
    try:
        reply = llm.chat_json(
            FOLLOWUP_PROMPT,
            [{"role": "user", "content": f"Facts: {facts}\n\nQuestion: {question}"}],
        )
    except llm.LLMError:
        return None
    answer = str(reply.get("answer") or "").strip()
    if not reply.get("found") or not answer or llm.makes_permit_claim(answer):
        return None
    return answer


# ---------- Project not listed (CITY-310) ----------


def contact_block(block_id: int) -> dict[str, Any]:
    """Permit Services card: every value from city_contacts.json and permits.json."""
    info = shared()
    services = contact(info.contact_key)
    city_hall = contact("city_hall")
    return {
        "type": "permit_contact",
        "id": block_id,
        "name": services["name"],
        "phone": services["phone"],
        "email": services["email"],
        "address": services["address"],
        "hours": services["hours"],
        "city_hall_hours": city_hall["hours"],
        "links": [
            ("Do I need a permit? chart", info.chart_url),
            ("Permit FAQ", info.faq_url),
            (link("rancho_cordova_online")["label"], info.apply_url),
        ],
    }
