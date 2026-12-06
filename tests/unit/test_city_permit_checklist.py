"""CITY-307: personal checklist and its Markdown download."""

from datetime import date

from app.models.city_permit import PermitProject
from app.services.city import permit_chat, permits
from app.services.city.contacts import CONFIRM_LINE


def test_checklist_has_documents_forms_and_apply_steps():
    project = permits.get_project("water_heater")
    items = permits.build_checklist(project, {}, "yes")
    assert items[: len(project.documents)] == project.documents
    assert "Read the form: Plumbing PME - Residential Permit" in items
    assert any("Rancho Cordova Online" in item for item in items)


def test_depends_adds_ask_permit_services():
    items = permits.build_checklist(
        permits.get_project("fence"), {"seven_feet": "depends"}, "depends"
    )
    assert "Ask Permit Services if your project needs a permit" in items


def test_answers_can_add_items_from_the_data():
    raw = permits.get_project("patio_cover").model_dump()
    raw["questions"][0]["checklist_if_yes"] = ["Site plan"]
    project = PermitProject.model_validate(raw)
    assert "Site plan" in permits.build_checklist(project, {"over_120": "yes"}, "yes")
    assert "Site plan" not in permits.build_checklist(project, {"over_120": "no"}, "no")


def test_markdown_has_title_date_items_and_confirm_line():
    project = permits.get_project("shed")
    items = permits.build_checklist(project, {}, "yes")
    text = permits.checklist_markdown(project, items, "yes", date(2026, 12, 6))
    assert text.startswith("# Permit checklist: Shed or small accessory building")
    assert "Made on December 6, 2026" in text
    assert "- [ ] Description of the work (scope)" in text
    assert "**Result:** Permit likely required" in text
    assert CONFIRM_LINE in text
    assert permits.checklist_file_name(project) == "permit-checklist-shed.md"


def test_make_my_checklist_chip_shows_the_checklist_block():
    state = permit_chat.start()
    permit_chat.respond(state, "water heater")
    assert "Make my checklist" in [c.label for c in state.messages[-1].choices]
    permit_chat.respond(state, permit_chat.MAKE_CHECKLIST)
    block = state.messages[-1].block
    assert block["type"] == "permit_checklist"
    assert block["file_name"] == "permit-checklist-water-heater.md"
