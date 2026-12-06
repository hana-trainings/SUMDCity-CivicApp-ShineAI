"""Result blocks for the Permit helper (RanchoPermit, doc 02 screen S11).

render_block(block) is passed to chat_panel. It draws:
- "permit_answer": the answer card with the result badge (icon and words), CITY-306.
- "permit_checklist": checkboxes plus a Markdown download, CITY-307.
- "permit_contact": the Permit Services contact card, CITY-310.

Every value in a block comes from data/city/ through app/services/city/permits.py.
"""

from typing import Any

from app.components.checklist import checklist
from app.components.city_cards import answer_card
from app.services.city.contacts import email_markdown, phone_markdown


def _answer(block: dict[str, Any]) -> None:
    answer_card(
        block["title"],
        block["badge"],
        block["lines"],
        block["links"],
        icon=block["icon"],
        key=f"permit-{block['id']}",
        badge_color=block["color"],
    )


def contact_lines(block: dict[str, Any]) -> list[str]:
    """The contact card's lines. Kept separate so tests can check the tel: link."""
    return [
        f":material/call: {phone_markdown(block['phone'])}",
        f":material/mail: {email_markdown(block['email'])}",
        f":material/location_on: {block['address']}",
        f":material/schedule: **Permit counter:** {block['hours']}",
        f":material/schedule: **City Hall:** {block['city_hall_hours']}",
    ]


def _contact(block: dict[str, Any]) -> None:
    answer_card(
        block["name"],
        "Ask Permit Services",
        contact_lines(block),
        block["links"],
        icon="support_agent",
        key=f"permit-contact-{block['id']}",
    )


def render_block(block: dict[str, Any]) -> None:
    kind = block.get("type")
    if kind == "permit_answer":
        _answer(block)
    elif kind == "permit_checklist":
        checklist(
            block["items"],
            key=f"permit-checklist-{block['id']}",
            download_name=block["file_name"],
            download_text=block["markdown"],
        )
    elif kind == "permit_contact":
        _contact(block)
