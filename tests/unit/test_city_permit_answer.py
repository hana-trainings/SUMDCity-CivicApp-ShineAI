"""CITY-306: permit answer card content comes from the data."""

import re

import pytest

from app.models.city_permit import PermitProject
from app.services.city import permits
from app.services.city.contacts import CONFIRM_LINE, contact


@pytest.mark.parametrize("project", permits.list_projects(), ids=lambda p: p.id)
@pytest.mark.parametrize("outcome", ["yes", "no", "depends"])
def test_every_answer_ends_with_confirm_line_and_has_no_fees(project, outcome):
    block = permits.answer_block(project, outcome, 1)
    text = " ".join(block["lines"])
    assert block["lines"][-1] == f"*{CONFIRM_LINE}*"
    assert not re.search(r"\$\s*\d", text)  # AC4: no fees, ever
    assert not re.search(r"\bfees?\b", text, re.IGNORECASE)  # whole word: "feet" is fine


def test_contact_comes_from_city_contacts():
    services = contact("permit_services")
    text = " ".join(permits.answer_block(permits.get_project("shed"), "yes", 1)["lines"])
    assert f"tel:{services['phone']}" in text
    assert f"mailto:{services['email']}" in text


def test_badges_use_icon_and_likely_or_depends_words():
    for outcome in ("yes", "no", "depends"):
        block = permits.answer_block(permits.get_project("fence"), outcome, 1)
        assert block["icon"]
        assert (
            "Likely" in block["badge"] or "likely" in block["badge"] or "Depends" in block["badge"]
        )
        assert "No permit needed" not in block["badge"]


def test_forms_are_link_buttons_plus_rancho_cordova_online():
    project = permits.get_project("roof")
    labels = [label for label, _ in permits.answer_block(project, "yes", 1)["links"]]
    assert labels[:2] == [form.name for form in project.forms]
    assert "Rancho Cordova Online" in labels


def test_california_code_projects_get_the_general_rule_note():
    project = PermitProject.model_validate(
        {**permits.get_project("fence").model_dump(), "rule_source": "california_code"}
    )
    lines = permits.answer_block(project, "depends", 1)["lines"]
    assert f"*{permits.CALIFORNIA_NOTE}*" in lines
    city_lines = permits.answer_block(permits.get_project("fence"), "depends", 1)["lines"]
    assert f"*{permits.CALIFORNIA_NOTE}*" not in city_lines
