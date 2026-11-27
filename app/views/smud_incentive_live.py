"""Incentive live search (SMUD-501): search smud.org and explain the results simply."""

from app.components.chat import chat_panel
from app.components.layout import page_header
from app.components.smud_incentives import render_block
from app.services.smud import incentives_live_chat

page_header(
    "Incentive live search",
    "Search smud.org and get a plain-English answer.",
    ":material/travel_explore:",
    "smud",
)
chat_panel(
    "smud_incentives_live",
    incentives_live_chat.start,
    incentives_live_chat.respond,
    placeholder="Search smud.org, e.g. heat pump rebates",
    render_block=render_block,
    uses_llm=True,
)
