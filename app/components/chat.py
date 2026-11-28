"""Reusable chat panel (CORE-06, doc 02 section 7).

A module page needs only this:

    from app.components.chat import chat_panel
    from app.services.smud import equipment

    chat_panel("smud_equipment", equipment.start, equipment.respond,
               placeholder="Which appliances do you use?", render_block=draw_block)

- start()  -> ChatState   builds the greeting (with suggestion chips).
- respond(state, text)    updates the state. The panel has ALREADY added the user's
                           message, so respond must not add it again.
- render_block(block)     draws rich content (results, receipts) under a message.

The panel draws the transcript, the chips under the latest assistant message, the input
and a Start over button. When state.status == "emergency" the input and chips are hidden
(source 6.3.1): only the emergency content and Start over remain.
"""

import traceback
from collections.abc import Callable
from typing import Any

import streamlit as st

from app.components.layout import setup_needed
from app.models.chat import ChatState
from app.services import llm
from app.utils.log import get_logger

logger = get_logger(__name__)

StartFn = Callable[[], ChatState]
RespondFn = Callable[[ChatState, str], None]
BlockRenderer = Callable[[dict[str, Any]], None]

ASSISTANT_AVATAR = ":material/support_agent:"
USER_AVATAR = ":material/person:"
ERROR_REPLY = "Something went wrong on my side. Please try again, or press **Start over**."
# Height of the scrolling transcript in pixels. Leaves room for the header, chips and
# input on a laptop screen; results inside the box scroll with the conversation.
TRANSCRIPT_HEIGHT = 520


def get_state(module_key: str, start: StartFn) -> ChatState:
    """This module's chat state, created with start() the first time."""
    if module_key not in st.session_state:
        st.session_state[module_key] = start()
    return st.session_state[module_key]


def reset(module_key: str) -> None:
    """Start over: forget only this module's state (CORE-06 AC4)."""
    st.session_state.pop(module_key, None)


def send(state: ChatState, shown_text: str, respond: RespondFn, value: str | None = None) -> None:
    """Add the user message, then let the module answer. Chips show a label, send a value."""
    state.add_user(shown_text)
    try:
        with st.spinner("Thinking..."):
            respond(state, value if value is not None else shown_text)
    except Exception as error:  # keep the chat alive; details go to the terminal only
        # Log WHERE it failed (file and line) but not the error message: messages such as
        # pydantic validation errors can contain the user's name, phone or address (NFR-PRIV-04).
        where = "".join(traceback.format_tb(error.__traceback__, limit=-3))
        logger.error("Chat handler failed: %s\n%s", type(error).__name__, where)
        state.add_assistant(ERROR_REPLY)


def _draw_messages(
    module_key: str, state: ChatState, render_block: BlockRenderer | None
) -> None:
    """The transcript, in a scroll box that follows the newest message.

    Why a fixed-height box? Streamlit does not scroll the PAGE after a rerun, so new answers
    (and the quick-reply chips) ended up below the screen. A container with a height and
    autoscroll=True always shows its bottom, and the chips sit right under it.
    Each message gets a keyed wrapper (msg-user-N / msg-assistant-N) so style.py can tell
    questions and answers apart (doc 02 section 7).
    """
    with st.container(height=TRANSCRIPT_HEIGHT, autoscroll=True, key=f"chat_box_{module_key}"):
        for index, message in enumerate(state.messages):
            avatar = ASSISTANT_AVATAR if message.role == "assistant" else USER_AVATAR
            with (
                st.container(key=f"msg-{message.role}-{index}"),
                st.chat_message(message.role, avatar=avatar),
            ):
                if message.content:
                    st.markdown(message.content)
                if message.block and render_block:
                    render_block(message.block)


def _chip_answer(module_key: str, state: ChatState) -> tuple[str, str] | None:
    """Draw chips under the latest assistant message; return (label, value) if one was picked."""
    last = state.messages[-1] if state.messages else None
    if last is None or last.role != "assistant" or not last.choices:
        return None
    choices = last.choices
    key = f"{module_key}_chips_{len(state.messages)}"  # new key per turn = no stale selection
    options = list(range(len(choices)))

    if last.multi_select:
        picked = st.pills(
            "Choose all that apply",
            options,
            selection_mode="multi",
            format_func=lambda i: choices[i].label,
            key=key,
        )
        if st.button("Send", key=f"{key}_send", icon=":material/send:", disabled=not picked):
            labels = ", ".join(choices[i].label for i in picked)
            values = ", ".join(choices[i].value for i in picked)
            return labels, values
        return None

    picked_one = st.pills(
        "Quick replies",
        options,
        format_func=lambda i: choices[i].label,
        key=key,
        label_visibility="collapsed",
    )
    if picked_one is None:
        return None
    return choices[picked_one].label, choices[picked_one].value


def chat_panel(
    module_key: str,
    start: StartFn,
    respond: RespondFn,
    *,
    placeholder: str = "Type your message",
    render_block: BlockRenderer | None = None,
    uses_llm: bool = True,
) -> ChatState:
    """Draw the whole chat for one module and handle one user action per run."""
    state = get_state(module_key, start)

    if uses_llm and not llm.is_configured():
        setup_needed()

    top_left, top_right = st.columns([3, 1], vertical_alignment="center")
    with top_left:
        progress = state.data.get("progress")
        if progress:
            st.caption(progress)
    with top_right:
        if st.button(
            "Start over", key=f"{module_key}_reset", icon=":material/restart_alt:", type="tertiary"
        ):
            reset(module_key)
            st.rerun()

    _draw_messages(module_key, state, render_block)

    if state.status == "emergency":
        return state  # safety first: no more normal intake until Start over

    chip = _chip_answer(module_key, state)
    typed = st.chat_input(placeholder, key=f"{module_key}_input", submit_mode="disable")

    if typed:
        send(state, typed, respond)
        st.rerun()
    elif chip:
        label, value = chip
        send(state, label, respond, value=value)
        st.rerun()
    return state
