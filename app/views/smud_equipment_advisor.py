"""Equipment advisor page (SMUD-601): chat about appliances, then a savings table."""

from app.components.chat import chat_panel
from app.components.layout import page_header
from app.components.smud_equipment import render_block
from app.services.smud import equipment_chat

page_header(
    "Equipment advisor",
    "See what you could save by running appliances outside 5–8 PM.",
    ":material/schedule:",
    "smud",
)
chat_panel(
    "smud_equipment",
    equipment_chat.start,
    equipment_chat.respond,
    placeholder="Which appliances do you run, and when?",
    render_block=render_block,
    uses_llm=False,
)
