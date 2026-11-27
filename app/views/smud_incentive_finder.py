"""Incentive finder (SMUD-401, SMUD-402): catalog programs + live smud.org pages."""

from app.components.chat import chat_panel
from app.components.layout import page_header
from app.components.smud_incentives import render_block
from app.services.smud import incentives_chat

page_header(
    "Incentive finder", "Find SMUD rebates that may fit your project.", ":material/savings:", "smud"
)
# Catalog matching is rule-based, so the page works without an OpenAI key (CORE-02 AC4).
chat_panel(
    "smud_incentives",
    incentives_chat.start,
    incentives_chat.respond,
    placeholder="What are you planning to buy or upgrade?",
    render_block=render_block,
    uses_llm=False,
)
