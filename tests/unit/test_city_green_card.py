"""RanchoGreen answer card (CITY-203) and the shared City answer_card component."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.components import style
from app.components.city_green import answer_lines
from app.config import routes
from app.services.city import green_chat, waste

APP = str(Path(__file__).resolve().parents[2] / "app" / "streamlit_app.py")


def chat(*messages: str):
    state = green_chat.start()
    for text in messages:
        state.add_user(text)
        green_chat.respond(state, text)
    return state


def answer(text: str) -> dict:
    """The answer card block for one typed item."""
    state = chat(text)
    return state.messages[-1].block


def site_names(block: dict) -> list[str]:
    return [site["name"].split(" ")[0] for site in block["sites"]]


# ---------- what the card shows ----------


def test_card_has_item_bin_icon_tip_rules_and_date():
    block = answer("pizza box")
    assert block["type"] == "green_answer"
    assert block["title"] == "Pizza box"
    assert block["bin_label"] == "Organics (green cart)"  # color in words
    assert block["bin_icon"] == "compost"  # and an icon
    assert block["tip"].startswith("Greasy or cheesy parts")
    assert block["rules"] == waste.bin_info("organics")["rules"]
    assert block["inferred"]  # the guide doesn't name pizza boxes, so we say so
    assert block["last_updated"] == "2026-11-27"
    assert block["programs"] == [] and block["sites"] == []


def test_battery_lists_its_curbside_program_and_every_site_that_takes_batteries():
    block = answer("battery")
    assert [p["name"] for p in block["programs"]] == ["Household battery collection"]
    assert site_names(block) == ["North", "Kiefer", "Sacramento", "Special"]


@pytest.mark.parametrize(
    ("text", "sites"),
    [
        ("propane tank", ["North"]),  # Kiefer only takes its own short list
        ("needle", ["North"]),
        ("old medicine", ["North"]),
        ("paint", ["North", "Kiefer", "Sacramento", "Special"]),
        ("antifreeze", ["North", "Kiefer"]),
    ],
)
def test_dropoff_sites_are_filtered_by_what_they_accept(text, sites):
    assert site_names(answer(text)) == sites


def test_needle_lists_the_sharps_program():
    assert [p["name"] for p in answer("syringe")["programs"]] == ["Home medical sharps"]


def test_fireworks_get_no_dropoff_sites():
    block = answer("fireworks")
    assert block["sites"] == []
    assert block["no_dropoff"] is True
    assert block["help_contact"] is None
    assert "No drop-off site in our list takes this item." in answer_lines(block)


def test_ewaste_lists_the_bulky_item_pickup():
    block = answer("old phone")
    assert block["bin_label"] == "Electronic waste"
    assert [p["name"] for p in block["programs"]] == [
        "Bulky item pickup (includes electronic waste)"
    ]
    assert block["sites"] == []


def test_unlisted_hazardous_item_gets_the_hauler_phone_not_a_wrong_site(fake_llm, fake_moderation):
    # Not in the data and no site lists it: show the hauler phone, never a guessed site.
    fake_llm.replies.append({"bin": "hazardous", "item": "nail polish remover", "confidence": 0.9})
    block = chat("nail polish remover").messages[-1].block
    assert block["sites"] == []
    assert block["help_contact"]["phone"] == "916-288-2800"


def test_card_lines_use_tappable_phone_links():
    lines = answer_lines(answer("motor oil"))
    text = "\n".join(lines)
    assert "[916-875-5555](tel:916-875-5555)" in text
    assert "Hours:" in text
    assert "Curbside: Used motor oil and filters." in text


# ---------- "Was this helpful?" ----------


@pytest.mark.parametrize("reply", ["Yes", "No"])
def test_helpful_chips_only_acknowledge(reply):
    state = chat("pizza box")
    assert [c.label for c in state.messages[-1].choices] == ["Yes", "No"]
    state = chat("pizza box", reply)
    assert "Thanks" in state.messages[-1].content or "thanks" in state.messages[-1].content
    assert state.messages[-1].block is None
    assert state.step == "item"


# ---------- shared answer_card component ----------


def _card_app() -> None:
    from app.components.city_cards import answer_card

    answer_card(
        "<b>Rubber duck</b>",
        "Trash cart",
        ["**Tip:** a line"],
        [("Official guide", "https://example.org/guide")],
        icon="delete",
        key="test",
    )


def test_answer_card_is_keyed_escapes_the_title_and_shows_badge_words():
    at = AppTest.from_function(_card_app, default_timeout=30)
    at.run()
    assert not at.exception, at.exception
    keys = {block.key for block in at.get("flex_container")}
    assert "answer-card-test" in keys
    bodies = [element.proto.body for element in at.get("html")]
    assert any("&lt;b&gt;Rubber duck&lt;/b&gt;" in body for body in bodies)
    assert not any("<b>Rubber duck</b>" in body for body in bodies)
    badge_text = " ".join(m.value for m in at.markdown)
    assert "Trash cart" in badge_text


def test_answer_card_css_is_at_the_end_of_the_stylesheet():
    css = style._CSS
    assert css.index("/* City answer card") > css.index("disclaimer footer")
    assert "!important" not in css


# ---------- page ----------


def test_page_shows_the_card_with_dropoff_sites_and_data_date():
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    at.switch_page(routes.CITY_GREEN)
    at.run()
    at.chat_input[0].set_value("battery").run()
    assert not at.exception, at.exception
    text = " ".join(m.value for m in at.markdown) + " ".join(c.value for c in at.caption)
    assert "Safety first" in text
    assert "Drop-off sites (free):" in text
    assert "Data last updated: Nov 27, 2026" in text
    assert "Was this helpful?" in text
    keys = {block.key for block in at.get("flex_container")}
    assert any(key and key.startswith("answer-card-green-") for key in keys)
