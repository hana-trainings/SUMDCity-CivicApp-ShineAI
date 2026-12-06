"""Grant navigator chat (RanchoGrant, doc 04 section 7, CITY-401 to CITY-410). Plain Python.

Flow:
1. Greeting chips: Find funding, Am I eligible?, Help me write a proposal (CITY-401).
2. Eligibility questions from grants.json, one per turn with chips. One typed sentence can
   answer several (keyword rules). Never asks twice (CITY-403).
3. Every program ranked with a preliminary result decided in Python (CITY-404, CITY-405).
4. Pick a program: its result card, then checklist (CITY-406), deadlines and reporting
   (CITY-407) or a draft proposal (CITY-408, CITY-409).
5. The only AI text is the draft. It passes the content check first, and the no-promise
   guard after (CITY-410). Without a key, the draft is an outline from the user's words.
"""

from datetime import date

from app.models.chat import ChatState, Choice, chips
from app.models.city_grant import GrantProgram
from app.services import moderation
from app.services.city import grants

TOPIC = "City grants for community groups"  # for the "I can only help with ..." message
FIND_FUNDING = "Find funding"
AM_I_ELIGIBLE = "Am I eligible?"
WRITE_PROPOSAL = "Help me write a proposal"
CHECKLIST = "Make my checklist"
DEADLINES = "Deadlines and reporting"
OTHER_PROGRAMS = "Other programs"
WRITE_AGAIN = "Write it again"
SHORTER = "Shorter"
START_OVER = "Start over"
NOT_SURE = "Not sure"
PROGRAM_PREFIX = "program:"  # chip value for a program, e.g. "program:ceif"

START_CHIPS = chips(FIND_FUNDING, AM_I_ELIGIBLE, WRITE_PROPOSAL)
GREETING = (
    "Hi! I help community groups explore City of Rancho Cordova funding. "
    "I can find programs that may fit, check preliminary eligibility, make a checklist "
    "and help draft a proposal. What would you like to do?"
)
MENU_HELP = "I can find funding, check if you may be eligible, or help you write a proposal."


def start() -> ChatState:
    state = ChatState()
    state.add_assistant(GREETING, choices=START_CHIPS)
    state.step = "menu"
    return state


def respond(state: ChatState, text: str) -> None:
    """Handle one user message. The chat panel has already added it to the transcript."""
    if _handle_command(state, text):
        return
    if state.step == "question":
        _answer_question(state, text)
        return
    if state.step == "draft_question":
        _answer_draft_question(state, text)
        return
    _free_text(state, text)


def _today() -> date:
    """Kept in one place so tests can replace it with a fixed date."""
    return date.today()


def _program(state: ChatState) -> GrantProgram | None:
    return grants.get_program(state.data.get("program_id", ""))


def _typed(state: ChatState) -> str:
    """Everything the user typed (not chips), for the red-flag keywords."""
    return " ".join(state.data.get("typed", []))


def _handle_command(state: ChatState, text: str) -> bool:
    """Chips that work at any step. True when the text was one of them."""
    program = _program(state)
    if text == START_OVER:
        _restart(state)
    elif text in (FIND_FUNDING, AM_I_ELIGIBLE):
        state.data["goal"] = "find"
        _continue_questions(state)
    elif text == WRITE_PROPOSAL:
        _start_draft(state)
    elif text.startswith(PROGRAM_PREFIX):
        chosen = grants.get_program(text.removeprefix(PROGRAM_PREFIX))
        if chosen is None:
            return False
        _choose_program(state, chosen)
    elif text == CHECKLIST and program:
        _show_checklist(state, program)
    elif text == DEADLINES and program:
        _show_deadlines(state, program)
    elif text == OTHER_PROGRAMS:
        _show_programs_or_pick(state)
    elif text in (WRITE_AGAIN, SHORTER) and program and state.fields.get("draft"):
        _write_draft(state, program, shorter=text == SHORTER)
    else:
        return False
    return True


def _restart(state: ChatState) -> None:
    fresh = start()
    state.messages, state.fields, state.data = fresh.messages, {}, fresh.data
    state.step, state.status = fresh.step, fresh.status


# ---------- Eligibility questions (CITY-403) ----------


def _answers(state: ChatState) -> dict[str, str]:
    return state.fields.setdefault("answers", {})


def _continue_questions(state: ChatState) -> None:
    """Ask the next unanswered question, or show the programs when all are answered."""
    question = grants.next_question(_answers(state))
    if question is None:
        state.data.pop("progress", None)
        _show_programs(state)
        return
    total = len(grants.questions())
    number = total - sum(1 for q in grants.questions() if q.id not in _answers(state)) + 1
    state.step = "question"
    state.data["question_id"] = question.id
    state.data["progress"] = f"Question {number} of {total}"
    labels = list(grants.question_chips(question))
    if NOT_SURE not in labels:
        labels.append(NOT_SURE)
    state.add_assistant(question.text, choices=chips(*labels))


def _answer_question(state: ChatState, text: str) -> None:
    question = next(q for q in grants.questions() if q.id == state.data.get("question_id"))
    value = grants.answer_value(question, text)
    if value is not None:
        _answers(state)[question.id] = value
    else:
        # A typed sentence: keep it for the red flags and fill whatever it answers.
        state.data.setdefault("typed", []).append(text)
        found = grants.fill_from_text(text, _answers(state))
        if not found:
            state.add_assistant(
                f"Please pick one of the answers below, or choose \"{NOT_SURE}\". {question.text}",
                choices=state.last_assistant().choices if state.last_assistant() else [],
            )
            return
        _answers(state).update(found)
    _continue_questions(state)


def _free_text(state: ChatState, text: str) -> None:
    """A typed message outside a question: fill answers, or understand the request."""
    state.data.setdefault("typed", []).append(text)
    found = grants.fill_from_text(text, _answers(state))
    lower = grants.normalize(text)
    if found:
        _answers(state).update(found)
        state.data["goal"] = "find"
        _continue_questions(state)
    elif any(word in lower for word in ("proposal", "write", "draft")):
        _start_draft(state)
    elif any(word in lower for word in ("deadline", "due", "when", "dates")):
        state.data["goal"] = "deadlines"
        _ask_program(state, "Which program do you want the dates for?")
    elif any(word in lower for word in ("checklist", "documents", "what do i need")):
        state.data["goal"] = "checklist"
        _ask_program(state, "Which program do you want a checklist for?")
    else:
        state.add_assistant(MENU_HELP, choices=START_CHIPS)


# ---------- Programs (CITY-404, CITY-405) ----------


def program_chips(programs: list[GrantProgram]) -> list[Choice]:
    return [Choice(label=p.name, value=f"{PROGRAM_PREFIX}{p.id}") for p in programs]


def _ask_program(state: ChatState, message: str) -> None:
    state.step = "pick_program"
    state.add_assistant(message, choices=program_chips(grants.load_programs()))


def _show_programs(state: ChatState) -> None:
    """Every program ranked by the rules (no AI), then "pick one" chips."""
    ranked = grants.rank_programs(_answers(state), _typed(state))
    state.step = "pick_program"
    state.add_assistant(
        "Here's how your project may fit each City program, best match first. "
        "Pick one to see its checklist, dates or a draft proposal.",
        choices=program_chips([program for program, _ in ranked]),
        block=grants.programs_block(_answers(state), _typed(state), _today(), len(state.messages)),
    )


def _show_programs_or_pick(state: ChatState) -> None:
    if grants.answers_complete(_answers(state)):
        _show_programs(state)
    else:
        _ask_program(state, "Which program do you want to look at?")


def _choose_program(state: ChatState, program: GrantProgram) -> None:
    """A program chip: go on with the goal (draft, dates, checklist) or show its card."""
    state.data["program_id"] = program.id
    goal = state.data.pop("goal", "")
    if goal == "draft":
        _ask_draft_question(state)
        return
    if goal == "deadlines":
        _show_deadlines(state, program)
        return
    if goal == "checklist":
        _show_checklist(state, program)
        return
    state.step = "program"
    if grants.answers_complete(_answers(state)):
        block = grants.eligibility_block(
            program, _answers(state), _typed(state), _today(), len(state.messages)
        )
        intro = f"Here's the preliminary check for **{grants.md(program.name)}**."
    else:
        block = grants.overview_block(program, _today(), len(state.messages))
        intro = f"Here's an overview of **{grants.md(program.name)}**."
    state.add_assistant(intro, choices=_program_chips(), block=block)


def _program_chips() -> list[Choice]:
    return chips(CHECKLIST, DEADLINES, WRITE_PROPOSAL, OTHER_PROGRAMS)


def _show_checklist(state: ChatState, program: GrantProgram) -> None:
    state.step = "program"
    state.add_assistant(
        f"Here's your checklist for **{grants.md(program.name)}**. "
        "Tick items as you go, and download it to keep.",
        choices=chips(DEADLINES, WRITE_PROPOSAL, OTHER_PROGRAMS),
        block=grants.checklist_block(program, _today(), len(state.messages)),
    )


def _show_deadlines(state: ChatState, program: GrantProgram) -> None:
    state.step = "program"
    state.add_assistant(
        f"Here are the dates and reporting rules for **{grants.md(program.name)}**.",
        choices=chips(CHECKLIST, WRITE_PROPOSAL, OTHER_PROGRAMS),
        block=grants.deadlines_block(program, _today(), len(state.messages)),
    )


# ---------- Draft proposal (CITY-408, CITY-409) ----------


def _start_draft(state: ChatState) -> None:
    """The draft needs a program first; then the four questions."""
    if _program(state) is None:
        state.data["goal"] = "draft"
        _ask_program(state, "Which program is the proposal for?")
        return
    state.fields["draft"] = {}
    _ask_draft_question(state)


def _ask_draft_question(state: ChatState) -> None:
    draft = state.fields.setdefault("draft", {})
    remaining = [(key, text) for key, text in grants.DRAFT_QUESTIONS if key not in draft]
    program = _program(state)
    if not remaining and program:
        state.data.pop("progress", None)
        _write_draft(state, program)
        return
    key, text = remaining[0]
    number = len(grants.DRAFT_QUESTIONS) - len(remaining) + 1
    state.step = "draft_question"
    state.data["draft_key"] = key
    state.data["progress"] = f"Proposal question {number} of {len(grants.DRAFT_QUESTIONS)}"
    state.add_assistant(text, choices=chips("Skip"))


def _answer_draft_question(state: ChatState, text: str) -> None:
    value = "" if grants.normalize(text) in ("skip", "not sure") else text.strip()
    state.fields.setdefault("draft", {})[state.data["draft_key"]] = value
    _ask_draft_question(state)


def _write_draft(state: ChatState, program: GrantProgram, *, shorter: bool = False) -> None:
    """Content check on the answers first (NFR-MOD-01), then one AI call (or the outline)."""
    answers = state.fields.get("draft", {})
    check = moderation.check_content(text=" ".join(v for v in answers.values() if v))
    if not check.allowed:
        state.add_assistant(moderation.flagged_message(TOPIC), choices=chips(START_OVER))
        return
    if check.ai_ok:
        text, from_ai = grants.write_draft(program, answers, shorter=shorter)
    else:  # no key or the check failed: rule-based outline only
        text, from_ai = grants.template_draft(program, answers), False
    state.step = "draft_done"
    state.add_assistant(
        "Here's a first draft. Edit it in the box, then download it.",
        choices=chips(WRITE_AGAIN, SHORTER, CHECKLIST, DEADLINES),
        block=grants.draft_block(program, answers, text, from_ai, len(state.messages)),
    )
