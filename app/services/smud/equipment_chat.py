"""Equipment Advisor chat (SMUD-601). Rule-based: no OpenAI needed.

Flow: which appliances? -> do they run during peak hours? -> results table.
A single message can answer both questions, e.g. the demo starter
"I run my EV charger and dryer around 6 PM on weekdays."
"""

import re

from app.models.chat import ChatState, Choice, chips
from app.models.smud_equipment import EquipmentAdvisorInput
from app.services.smud import equipment

DEMO_STARTER = "I run my EV charger and dryer around 6 PM on weekdays."
RESULT_BLOCK = "equipment_result"

# Words people use for each appliance (language helpers, not data, so they stay here).
# Keys must match the appliance ids in tou_schedules.json.
APPLIANCE_PATTERNS: dict[str, list[str]] = {
    "ev_charger": [r"\bev\b", r"electric (car|vehicle)", r"car charg", r"\bev charg"],
    "clothes_dryer": [r"\bdryer", r"\bdrying (clothes|laundry)"],
    # "(?<!dish )" stops "dish washer" from also counting as a clothes washer.
    "clothes_washer": [r"(?<!dish )\bwasher\b", r"washing machine"],
    "dishwasher": [r"dish ?washer", r"\bdishes\b"],
    "water_heater": [r"water heater", r"\bhot water\b"],
    "pool_pump": [r"\bpool\b"],
}

YES_PATTERN = re.compile(r"\b(yes|yeah|yep|yup|sure|usually|often|during peak)\b")
NO_PATTERN = re.compile(r"\b(no|nope|never|not|rarely)\b")
OFF_PEAK_PATTERN = re.compile(r"off[ -]?peak|overnight|at night|in the morning|middle of the day")
# "6 PM", "6:30 pm", "6 p.m."
TIME_PATTERN = re.compile(r"\b(before|after)?\s*(\d{1,2})(?::(\d{2}))?\s*([ap])\.?m\b")


UNSURE_PATTERN = re.compile(r"not sure|don'?t know|no idea|maybe|sometimes")


def _sentence_case(text: str) -> str:
    """'Weekdays 5 PM to 8 PM' -> 'weekdays 5 PM to 8 PM' for use mid-sentence."""
    return text[:1].lower() + text[1:]


def _normalize(text: str) -> str:
    # Chip values are ids like "ev_charger"; turning "_" into a space lets one parser read both.
    return text.lower().replace("_", " ")


def parse_appliances(text: str) -> list[str]:
    """Appliance ids mentioned in the text, in seed order. Example: "dryer and EV" -> both."""
    words = _normalize(text)
    found = []
    for appliance_id in equipment.appliance_catalog():
        patterns = APPLIANCE_PATTERNS.get(appliance_id, [])
        if any(re.search(pattern, words) for pattern in patterns):
            found.append(appliance_id)
    return found


def _to_24h(hour: int, minute: int, am_pm: str) -> float:
    hour = hour % 12 + (12 if am_pm == "p" else 0)
    return hour + minute / 60


def _time_answer(words: str) -> bool | None:
    """True/False if a clock time says whether use is inside the peak window, else None."""
    start, end = equipment.peak_window_hours()
    answers = []
    for before_after, hour, minute, am_pm in TIME_PATTERN.findall(words):
        when = _to_24h(int(hour), int(minute or 0), am_pm)
        if before_after == "before":
            answers.append(when > start)  # "before 5 PM" is off peak; "before 7 PM" may not be
        elif before_after == "after":
            answers.append(when < end)  # "after 8 PM" is off peak
        else:
            answers.append(start <= when < end)
    if not answers:
        return None
    return any(answers)


def parse_runs_at_peak(text: str) -> bool | None:
    """Does the user run appliances on weekdays during the peak window? None = can't tell."""
    words = _normalize(text)
    if UNSURE_PATTERN.search(words):
        return None  # better to ask with Yes/No chips than to guess
    # Peak prices are weekdays only, so weekend-only use is off peak.
    if "weekend" in words and "weekday" not in words:
        return False
    if OFF_PEAK_PATTERN.search(words):
        return False
    by_time = _time_answer(words)
    if by_time is not None:
        return by_time
    if NO_PATTERN.search(words):
        return False
    if YES_PATTERN.search(words) or re.search(r"\bpeak\b", words):
        return True
    return None


def appliance_choices() -> list[Choice]:
    """One chip per appliance in the seed; the value is the appliance id."""
    return [Choice(label=item["name"], value=appliance_id)
            for appliance_id, item in equipment.appliance_catalog().items()]


def start() -> ChatState:
    state = ChatState()
    choices = [*appliance_choices(), Choice(label=DEMO_STARTER, value=DEMO_STARTER)]
    state.add_assistant(
        "Hi! I can estimate what you'd save by running appliances outside SMUD's peak hours. "
        "Which appliances do you use?",
        choices,
        multi_select=True,
    )
    state.step = "appliances"
    return state


def _ask_appliances_again(state: ChatState) -> None:
    state.step = "appliances"
    state.add_assistant(
        "I didn't catch an appliance. Which ones do you use?",
        appliance_choices(),
        multi_select=True,
    )


def _ask_peak(state: ChatState) -> None:
    state.step = "peak"
    window = equipment.peak_window_description()
    state.add_assistant(
        f"Got it. Do you usually run them during peak hours ({_sentence_case(window)})?",
        chips("Yes", "No"),
    )


def _show_results(state: ChatState) -> None:
    inputs = EquipmentAdvisorInput(
        appliances=state.fields["appliances"],
        runs_during_peak=state.fields["runs_at_peak"],
    )
    result = equipment.advise(inputs)
    if result.runs_during_peak:
        text = (
            f"Moving these out of peak hours could save about "
            f"**${result.total_monthly_savings:,.2f} a month**."
        )
    else:
        text = (
            "Good news: you're already off peak, so there's nothing extra to save. "
            f"Keep running them outside {_sentence_case(result.peak_window)}."
        )
    text += " Want to check other appliances? Pick them below."
    # result_id makes each result card's widget key unique when the user asks more than once.
    block = {
        "type": RESULT_BLOCK,
        "result_id": len(state.messages),
        "data": result.model_dump(),
    }
    state.add_assistant(text, appliance_choices(), multi_select=True, block=block)
    state.status = "reported"
    state.step = "appliances"


def respond(state: ChatState, text: str) -> None:
    """Handle one user message. The chat panel has already added it to the transcript."""
    if state.status == "reported":
        # A new message after results starts a fresh question with other appliances.
        state.fields = {}
        state.status = "collecting"

    found = parse_appliances(text)
    if found:
        state.fields["appliances"] = found

    # Only read a peak answer when it can belong to this question: while we're asking it,
    # or when the same message names appliances (so a stray "no" isn't misread).
    if state.step == "peak" or found:
        runs_at_peak = parse_runs_at_peak(text)
        if runs_at_peak is not None:
            state.fields["runs_at_peak"] = runs_at_peak

    if not state.fields.get("appliances"):
        _ask_appliances_again(state)
    elif "runs_at_peak" not in state.fields:
        if state.step == "peak":
            state.add_assistant(
                "Sorry, I didn't catch that. Do they run on weekdays during peak hours?",
                chips("Yes", "No"),
            )
        else:
            _ask_peak(state)
    else:
        _show_results(state)
