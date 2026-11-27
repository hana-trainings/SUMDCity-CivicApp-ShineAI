"""Report Issue chat (SMUD-301 to 306). Plain Python: no Streamlit here.

The page hands start() and respond() to chat_panel. On every message respond():
1. runs the safety gate FIRST (SMUD-302): danger -> emergency panel, no case, chat locked;
2. otherwise continues the confirm step, the "change" step or the current flow step;
3. or, with no flow yet, detects the report type and starts a flow (SMUD-301).

Fully rule-based, so it works without OpenAI.
"""

from types import ModuleType
from typing import Any

from pydantic import ValidationError

from app.models.chat import ChatState, Choice, chips
from app.models.smud_issue import EmergencyInfo
from app.services import territory
from app.services.smud import issue_cases, issue_safety, power_theft_flow, streetlight_flow
from app.services.smud.issue_report_types import (
    detect_report_type,
    has_change_words,
    is_confirm,
    normalize,
    pole_graffiti_info,
)
from app.utils.log import get_logger

logger = get_logger(__name__)

FLOWS: dict[str, ModuleType] = {"streetlight": streetlight_flow, "power_theft": power_theft_flow}
START_CHIPS = ("Streetlight out", "Power theft", "Power line down", "Something else")
GREETING = (
    "Hi! I can help you report a dark street light or suspected power theft. "
    "What would you like to report?"
)
FLOW_INTROS = {
    "streetlight": "Thanks for reporting this street light.",
    "power_theft": "Thanks for letting SMUD know. Your report stays private.",
}
INTRO_NOTE = "I'll ask a few short questions. Nothing is saved until you check it at the end."
CONFIRM_CHOICES = [Choice(label="Submit report", value="submit"),
                   Choice(label="Change something", value="change")]
ACKS = ("Got it.", "Thanks.", "Okay.", "Great.")

def start() -> ChatState:
    state = ChatState()
    state.add_assistant(GREETING, chips(*START_CHIPS))
    return state


def respond(state: ChatState, text: str) -> None:
    """Handle one user message. The panel already added it to the transcript."""
    emergency = issue_safety.check_emergency(text)  # safety first, on every message
    if emergency:
        _show_emergency(state, emergency)
        return
    if state.status == "emergency":
        return  # only Start over leaves emergency mode (the panel hides the input anyway)
    if state.status == "complete":
        state.add_assistant("Your report is saved. Press **Start over** to report something else.")
        return
    if state.step == "confirm":
        _handle_confirm(state, text)
    elif state.step == "change":
        _handle_change(state, text)
    elif state.data.get("flow"):
        _answer_step(state, text)
    else:
        _route(state, text)


# ---------- safety and routing ----------


def _show_emergency(state: ChatState, info: EmergencyInfo) -> None:
    state.status = "emergency"
    state.step = None
    state.data["progress"] = None
    logger.info("Report Issue emergency shown: type=%s", info.issue_type.value)
    state.add_assistant(
        "This sounds dangerous, so I won't take a report here. Please call **911** now.",
        block={"type": "emergency", "data": info.model_dump(mode="json")},
    )


def _route(state: ChatState, text: str) -> None:
    kind = detect_report_type(text)
    if kind == "pole_graffiti":
        _show_coming_soon(state)
    elif kind == "unknown":
        state.add_assistant(
            "I can help with a dark street light or suspected power theft. "
            "If a power line is down or sparking, that's an emergency. Which one is it?",
            chips("Streetlight out", "Power theft", "Power line down"),
        )
    else:
        _start_flow(state, kind, text)


def _show_coming_soon(state: ChatState) -> None:
    info = pole_graffiti_info()
    state.add_assistant(
        "Reporting signs or graffiti on poles is coming soon. For now, please use SMUD's page. "
        "Can I help with a street light or power theft instead?",
        chips("Streetlight out", "Power theft"),
        block={
            "type": "coming_soon",
            "id": len(state.messages),  # unique widget key per message
            "title": f"{info['label']}: coming soon",
            "text": "Use SMUD's official page to report it today.",
            "url": info["url"],
        },
    )


def _start_flow(state: ChatState, kind: str, text: str) -> None:
    state.data["flow"] = kind
    state.fields = {}
    FLOWS[kind].extract_ahead(state.fields, text)  # e.g. an address in the first message
    _ask_next(state, f"{FLOW_INTROS[kind]} {INTRO_NOTE}\n\n")


# ---------- flow steps ----------


def _flow(state: ChatState) -> ModuleType:
    return FLOWS[state.data["flow"]]


def _ask_next(state: ChatState, prefix: str = "") -> None:
    """Ask the first unanswered question, or show the confirm card when all are answered."""
    flow = _flow(state)
    step = flow.next_step(state.fields)
    state.step = step
    state.data["progress"] = flow.progress(step)
    if step == "confirm":
        _show_confirm(state, prefix)
        return
    question, options, multi = flow.question(state.fields, step)
    state.add_assistant(prefix + question, _choices(options), multi_select=multi)


def _answer_step(state: ChatState, text: str) -> None:
    flow = _flow(state)
    result = flow.apply_answer(state.fields, state.step, text)
    if not result.ok:
        _, options, multi = flow.question(state.fields, state.step)
        state.add_assistant(
            result.message,
            _choices(result.choices or options),
            multi_select=multi and not result.choices,
        )
        return
    flow.extract_ahead(state.fields, text)
    _ask_next(state, ACKS[len(state.messages) % len(ACKS)] + " ")  # vary the tone a little


def _choices(options: list[tuple[str, str]]) -> list[Choice]:
    return [Choice(label=label, value=value) for label, value in options]


# ---------- confirm, change and submit ----------


def _show_confirm(state: ChatState, prefix: str = "") -> None:
    # Only the newest confirm card may use the styled "confirm_card" key (keys are unique).
    for message in state.messages:
        if message.block and message.block.get("type") == "confirm":
            message.block = {**message.block, "type": "confirm_old"}
    state.add_assistant(
        prefix + "Here's your report. Does everything look right?",
        list(CONFIRM_CHOICES),
        block={"type": "confirm", "rows": _flow(state).summary_rows(state.fields)},
    )


def _handle_confirm(state: ChatState, text: str) -> None:
    if is_confirm(text):  # clean "yes" only; "yes but the phone is wrong" is a change
        _submit(state)
    elif has_change_words(text):
        state.step = "change"
        state.add_assistant(
            "Sure. What would you like to change?", _choices(_flow(state).change_choices())
        )
    else:
        state.add_assistant(
            "When it looks right, tap **Submit report**. Or tap **Change something**.",
            list(CONFIRM_CHOICES),
        )


def _handle_change(state: ChatState, text: str) -> None:
    options = _flow(state).change_choices()
    norm = normalize(text)
    step = next((value for label, value in options if norm in (value, label.lower())), None)
    if step is None:  # typed text: accept a label word like "phone" or "address"
        step = next((value for label, value in options if norm and norm in label.lower()), None)
    if step is None:
        state.add_assistant("Which part should I change? Tap one.", _choices(options))
        return
    _flow(state).forget(state.fields, step)
    _ask_next(state, "Okay. ")


def _emergency_in_answers(fields: dict[str, Any]) -> EmergencyInfo | None:
    """Defense in depth: run the safety gate over every saved answer before submitting.

    Each answer is checked on its own, so words from two different answers never
    combine into a false alarm.
    """
    for value in fields.values():
        texts = value.values() if isinstance(value, dict) else [value]
        for text in texts:
            if isinstance(text, str) and (info := issue_safety.check_emergency(text)):
                return info
    return None


def _submit(state: ChatState) -> None:
    kind = state.data["flow"]
    emergency = _emergency_in_answers(state.fields)
    if emergency:
        _show_emergency(state, emergency)
        return
    try:
        report = _flow(state).build_report(state.fields)
        receipt = issue_cases.submit_case(kind, report)
    except ValidationError as error:
        logger.warning("Report Issue validation failed: %s", type(error).__name__)
        state.add_assistant(
            "Some details look incomplete. Tap **Change something** to fix them.",
            list(CONFIRM_CHOICES),
        )
        return
    except issue_cases.OutOfTerritoryError:
        state.add_assistant(
            f"{territory.OUT_OF_AREA_MESSAGE} You can check an address here: "
            f"{territory.official_lookup_url()}",
            [CONFIRM_CHOICES[1]],
        )
        return
    state.status = "complete"
    state.step = None
    state.data["progress"] = None
    state.add_assistant(
        "Your report is saved. Here's your receipt.",
        block={"type": "receipt", "data": receipt.model_dump()},
    )

