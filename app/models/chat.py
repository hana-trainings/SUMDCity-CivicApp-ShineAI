"""Chat data shapes shared by every chat module (CORE-06, source spec section 9).

A module's service works on a ChatState and never touches Streamlit:

    def respond(state: ChatState, user_text: str) -> None:
        state.fields["zip_code"] = "95814"
        state.add_assistant("Thanks! How many people live there?", choices=[...])

The chat_panel component stores one ChatState per module in st.session_state,
draws it, and calls respond() when the user types or taps a chip.
"""

from typing import Any, Literal

from pydantic import BaseModel, Field

SessionStatus = Literal["collecting", "reported", "complete", "emergency"]


class Choice(BaseModel):
    """A quick-reply chip. `value` is what gets sent as the user's answer."""

    label: str
    value: str


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    choices: list[Choice] = Field(default_factory=list)
    multi_select: bool = False  # True: user may pick several chips, then press Send
    # Optional rich content drawn under the text, e.g. {"type": "bill_result", "data": {...}}.
    # The page's render_block function knows how to draw each type.
    block: dict[str, Any] | None = None


class ChatState(BaseModel):
    messages: list[ChatMessage] = Field(default_factory=list)
    status: SessionStatus = "collecting"
    fields: dict[str, Any] = Field(default_factory=dict)  # answers collected so far
    step: str | None = None  # current question in a guided flow
    data: dict[str, Any] = Field(default_factory=dict)  # module scratch space (flow type, etc.)

    def add_assistant(
        self,
        content: str,
        choices: list[Choice] | None = None,
        *,
        multi_select: bool = False,
        block: dict[str, Any] | None = None,
    ) -> ChatMessage:
        message = ChatMessage(
            role="assistant",
            content=content,
            choices=choices or [],
            multi_select=multi_select,
            block=block,
        )
        self.messages.append(message)
        return message

    def add_user(self, content: str) -> ChatMessage:
        message = ChatMessage(role="user", content=content)
        self.messages.append(message)
        return message

    def last_assistant(self) -> ChatMessage | None:
        for message in reversed(self.messages):
            if message.role == "assistant":
                return message
        return None

    def history_for_llm(self, limit: int = 12) -> list[dict[str, str]]:
        """Recent messages as plain role/content dicts for the OpenAI API (no blocks)."""
        return [{"role": m.role, "content": m.content} for m in self.messages[-limit:]]


def chips(*labels: str) -> list[Choice]:
    """Shortcut: chips whose value equals their label, e.g. chips("Yes", "No")."""
    return [Choice(label=label, value=label) for label in labels]
