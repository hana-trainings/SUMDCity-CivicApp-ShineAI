"""CITY-310: project not listed -> Permit Services contact card from the data."""

from app.components.city_permit import contact_lines
from app.services.city import permit_chat, permits
from app.services.city.contacts import contact
from app.services.seed_data import load_json


def test_something_else_shows_the_contact_card_and_chips():
    state = permit_chat.start()
    permit_chat.respond(state, permit_chat.SOMETHING_ELSE)
    last = state.messages[-1]
    assert last.block["type"] == "permit_contact"
    assert [c.label for c in last.choices] == ["Try another project", "Start over"]


def test_card_values_come_from_the_data_files():
    block = permits.contact_block(3)
    services = contact("permit_services")
    shared = load_json("city/permits.json")["shared"]
    assert block["phone"] == services["phone"]
    assert block["email"] == services["email"]
    assert block["city_hall_hours"] == contact("city_hall")["hours"]
    urls = [url for _, url in block["links"]]
    assert shared["chart_url"] in urls and shared["faq_url"] in urls


def test_phone_is_a_tel_link():
    lines = contact_lines(permits.contact_block(3))
    phone = contact("permit_services")["phone"]
    assert f"[{phone}](tel:{phone})" in lines[0]


def test_try_another_project_lists_the_projects():
    state = permit_chat.start()
    permit_chat.respond(state, permit_chat.SOMETHING_ELSE)
    permit_chat.respond(state, permit_chat.TRY_ANOTHER)
    assert state.step == "choose_project"
