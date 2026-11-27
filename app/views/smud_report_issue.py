"""Report an issue (SMUD-301 to 306): a friendly chat, never a long form (source 6.3.0)."""

from app.components.chat import chat_panel
from app.components.layout import page_header, safety_strip
from app.components.smud_issue import render_block
from app.services.smud import issue_chat

page_header(
    "Report an issue",
    "Tell us what's wrong in your own words. We'll guide you step by step.",
    ":material/report:",
    "smud",
)
safety_strip()
chat_panel(
    "smud_issue",
    issue_chat.start,
    issue_chat.respond,
    placeholder="Describe the problem and where it is",
    render_block=render_block,
    uses_llm=False,  # fully rule-based, so it works without an OpenAI key
)
