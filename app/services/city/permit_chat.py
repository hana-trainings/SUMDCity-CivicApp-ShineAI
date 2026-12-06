"""Permit helper chat (RanchoPermit, doc 04 section 6, CITY-301 to CITY-310). Plain Python.

Flow:
1. The resident describes the project. match_project finds it by name or alias (CITY-303).
   Several matches -> "Did you mean...?" chips. None -> content check, then the AI may
   pick a project id from the data, confirmed with Yes / Choose another (CITY-304).
   Still none -> "I don't have that project yet." with every project as a chip.
2. "depends" projects ask their questions from the data, one per turn (CITY-305).
3. The answer card: the result is decided in Python from the data (CITY-306).
4. "Make my checklist" -> checkboxes and a download (CITY-307).
5. Free questions after an answer -> one grounded LLM call on this project's facts only,
   checked by the no-guarantee guard (CITY-308, CITY-309).
6. "Something else" or no answer -> the Permit Services contact card (CITY-310).

Facts always come from data/city/permits.json and city_contacts.json.
"""

from datetime import date

from app.models.chat import ChatState, Choice, chips
from app.models.city_permit import PermitProject
from app.services import moderation
from app.services.city import permits
from app.services.city.contacts import CONFIRM_LINE

TOPIC = "home project permits"  # for the "I can only help with ..." message
SOMETHING_ELSE = "Something else"
MAKE_CHECKLIST = "Make my checklist"
TRY_ANOTHER = "Try another project"
CHOOSE_ANOTHER = "Choose another"
START_OVER = "Start over"
YES = "Yes"
PROJECT_PREFIX = "project:"  # chip value for a project, e.g. "project:shed"

START_CHIPS = chips("Patio cover", "ADU", "Water heater", "Solar panels", SOMETHING_ELSE)
GREETING = (
    "Hi! Tell me about your home project and I'll check if it may need a City permit, "
    "then help you make a checklist. What are you planning?"
)


def start() -> ChatState:
    state = ChatState()
    state.add_assistant(GREETING, choices=START_CHIPS)
    state.step = "project"
    return state


def respond(state: ChatState, text: str) -> None:
    """Handle one user message. The chat panel has already added it to the transcript."""
    if _handle_command(state, text):
        return
    if state.step == "confirm_ai" and _answer_confirm(state, text):
        return
    if state.step == "question" and _answer_question(state, text):
        return
    if state.step == "answered":
        _after_answer(state, text)
        return
    find_project(state, text)


def _handle_command(state: ChatState, text: str) -> bool:
    """Chips that work at any step. True when the text was one of them."""
    if text == START_OVER:
        _restart(state)
    elif text in (TRY_ANOTHER, CHOOSE_ANOTHER):
        ask_from_list(state, "Which project is it? Pick one, or describe it in your own words.")
    elif text == SOMETHING_ELSE:
        show_contact(
            state, "I may not have that project yet. Permit Services can tell you for sure:"
        )
    elif text.startswith(PROJECT_PREFIX):
        project = permits.get_project(text.removeprefix(PROJECT_PREFIX))
        if project is None:
            return False
        begin_project(state, project)
    elif text == MAKE_CHECKLIST and state.data.get("project_id"):
        show_checklist(state)
    else:
        return False
    return True


def _restart(state: ChatState) -> None:
    """ "Start over" chip: same as the Start over button, but from inside the chat."""
    fresh = start()
    state.messages, state.fields, state.data = fresh.messages, {}, fresh.data
    state.step, state.status = fresh.step, fresh.status


# ---------- Finding the project ----------


def project_chips(projects: list[PermitProject]) -> list[Choice]:
    """One chip per project: shows the name, sends "project:<id>"."""
    return [Choice(label=p.name, value=f"{PROJECT_PREFIX}{p.id}") for p in projects]


def ask_from_list(state: ChatState, message: str) -> None:
    state.step = "choose_project"
    state.data.pop("progress", None)
    state.add_assistant(
        message, choices=[*project_chips(permits.list_projects()), *chips(SOMETHING_ELSE)]
    )


def find_project(state: ChatState, text: str) -> None:
    """Data first (CITY-303); the AI only when the data finds nothing (CITY-304)."""
    matches = permits.match_project(text)
    if len(matches) == 1:
        begin_project(state, matches[0])
        return
    if len(matches) > 1:
        state.step = "choose_project"
        state.add_assistant(
            "Did you mean one of these?", choices=[*project_chips(matches), *chips(SOMETHING_ELSE)]
        )
        return
    _ai_fallback(state, text)


def _ai_fallback(state: ChatState, text: str) -> None:
    """No match in the data: content check first (NFR-MOD-01), then one AI call."""
    check = moderation.check_content(text=text)
    if not check.allowed:
        state.add_assistant(moderation.flagged_message(TOPIC))
        return
    picked = permits.ai_pick_project(text) if check.ai_ok else None
    project = permits.get_project(picked) if picked else None
    if project is None:  # no key, unsure or invented id: the "none" path
        ask_from_list(state, "I don't have that project yet. Is it one of these?")
        return
    state.step = "confirm_ai"
    state.data["pending_project"] = project.id
    state.add_assistant(
        f"It sounds like a **{project.name.lower()}**. Is that right?",
        choices=chips(YES, CHOOSE_ANOTHER),
    )


def _answer_confirm(state: ChatState, text: str) -> bool:
    """Yes / Choose another after the AI's guess. False: treat the text as a new project."""
    answer = permits.normalize(text)
    if answer in ("no", "nope", "not right", "wrong"):
        state.data.pop("pending_project", None)
        ask_from_list(state, "OK! Which project is it? Pick one, or describe it in your own words.")
        return True
    if answer not in ("yes", "yep", "yeah", "correct", "right"):
        return False
    project = permits.get_project(state.data.pop("pending_project", ""))
    if project is None:
        return False
    begin_project(state, project)
    return True


# ---------- Questions (CITY-305) ----------


def current_project(state: ChatState) -> PermitProject | None:
    return permits.get_project(state.data.get("project_id", ""))


def begin_project(state: ChatState, project: PermitProject) -> None:
    """A new project: forget old answers, then ask its questions or answer right away."""
    state.data["project_id"] = project.id
    state.data.pop("pending_project", None)
    state.fields = {"project": project.id, "answers": {}}
    if project.permit_required == "depends" and project.questions:
        ask_next_question(state, project, intro=f"Got it: **{project.name.lower()}**. ")
    else:
        show_answer(state, project)  # AC4: yes/no projects skip the questions


def ask_next_question(state: ChatState, project: PermitProject, intro: str = "") -> None:
    """Ask the first unanswered question, or show the answer when all are answered."""
    answers = state.fields.setdefault("answers", {})
    remaining = [q for q in project.questions if q.id not in answers]
    if not remaining:
        show_answer(state, project)
        return
    question = remaining[0]
    number = len(project.questions) - len(remaining) + 1
    state.step = "question"
    state.data["question_id"] = question.id
    state.data["progress"] = f"Question {number} of {len(project.questions)}"
    state.add_assistant(f"{intro}{question.text}", choices=chips(*question.chips))


def _answer_question(state: ChatState, text: str) -> bool:
    """Store the chip's outcome. False: not an answer, so treat it as a new project."""
    project = current_project(state)
    if project is None:
        return False
    outcome = permits.outcome_for_chip(project, state.data.get("question_id", ""), text)
    if outcome is None:
        if permits.match_project(text):
            return False  # they named a different project
        question = next(q for q in project.questions if q.id == state.data.get("question_id"))
        state.add_assistant(
            f"Please pick one of the answers below. {question.text}",
            choices=chips(*question.chips),
        )
        return True
    state.fields["answers"][state.data["question_id"]] = outcome
    ask_next_question(state, project)
    return True


# ---------- Answer, checklist, follow-ups ----------


def show_answer(state: ChatState, project: PermitProject) -> None:
    """The answer card (CITY-306). The result comes from decide_permit, never the AI."""
    outcome = permits.decide_permit(project, state.fields.get("answers", {}))
    state.fields["outcome"] = outcome
    state.step = "answered"
    state.data.pop("progress", None)
    state.add_assistant(
        f"Here's what I found for **{project.name.lower()}**. "
        'You can also ask me a question about it, like "How long is a permit valid?"',
        choices=chips(MAKE_CHECKLIST, TRY_ANOTHER),
        block=permits.answer_block(project, outcome, len(state.messages)),
    )


def show_checklist(state: ChatState) -> None:
    project = current_project(state)
    if project is None:
        return
    outcome = state.fields.get("outcome") or permits.decide_permit(project, {})
    block = permits.checklist_block(
        project, state.fields.get("answers", {}), outcome, len(state.messages), date.today()
    )
    state.add_assistant(
        "Here's your checklist. Tick items as you go, and download it to keep.",
        choices=chips(TRY_ANOTHER),
        block=block,
    )


def _after_answer(state: ChatState, text: str) -> None:
    """After an answer: another project switches (AC4), anything else is a follow-up."""
    project = current_project(state)
    matches = permits.match_project(text)
    if project is None or (matches and [m.id for m in matches] != [project.id]):
        find_project(state, text)
        return
    check = moderation.check_content(text=text)
    if not check.allowed:
        state.add_assistant(moderation.flagged_message(TOPIC))
        return
    answer = permits.followup_answer(project, text) if check.ai_ok else None
    if answer is None:
        show_contact(
            state, "I don't have that detail in my information. Permit Services can answer it:"
        )
        state.step = "answered"  # stay on this project for more questions
        return
    state.add_assistant(f"{answer}\n\n*{CONFIRM_LINE}*", choices=chips(MAKE_CHECKLIST, TRY_ANOTHER))


def show_contact(state: ChatState, message: str) -> None:
    """The Permit Services contact card (CITY-310)."""
    state.step = "contact"
    state.data.pop("progress", None)
    state.add_assistant(
        message,
        choices=chips(TRY_ANOTHER, START_OVER),
        block=permits.contact_block(len(state.messages)),
    )
