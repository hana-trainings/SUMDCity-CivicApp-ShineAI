"""CITY-406: application checklist and its Markdown download."""

from datetime import date

from app.services.city import grant_chat, grants
from app.services.city.contacts import CONFIRM_LINE, contact


def test_ceif_checklist_has_budget_pdf_and_steps_from_data():
    ceif = grants.get_program("ceif")
    items = grants.build_grant_checklist(ceif)
    assert items[: len(ceif.documents)] == ceif.documents
    assert any("budget as a PDF" in item for item in items)
    assert any("Submit online" in item for item in items)


def test_markdown_has_contact_portal_and_confirm_line():
    ceif = grants.get_program("ceif")
    text = grants.grant_checklist_markdown(
        ceif, grants.build_grant_checklist(ceif), date(2026, 12, 6)
    )
    person = contact("ceif_grants")
    assert text.startswith("# Grant checklist: Community Enhancement")
    assert person["email"] in text and person["phone"] in text
    assert ceif.portal_url in text
    assert CONFIRM_LINE in text


def test_micro_grant_markdown_shows_the_application_email():
    micro = grants.get_program("micro_grant")
    text = grants.grant_checklist_markdown(
        micro, grants.build_grant_checklist(micro), date(2026, 12, 6)
    )
    assert micro.application_email in text


def test_checklist_chip_after_choosing_a_program():
    state = grant_chat.start()
    grant_chat.respond(state, "program:ceif")
    grant_chat.respond(state, grant_chat.CHECKLIST)
    block = state.messages[-1].block
    assert block["type"] == "grant_checklist"
    assert block["file_name"] == "grant-checklist-ceif.md"
