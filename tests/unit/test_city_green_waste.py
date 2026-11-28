"""RanchoGreen item matching and bin facts (CITY-201). Plain Python, no AI."""

import pytest

from app.services.city import waste


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("Pizza box", "pizza box"),
        ("Where does a GREASY PIZZA BOX go?", "pizza box"),
        ("Battery", "battery"),
        ("Old phone", "cell phone"),
        ("Plastic bag", "plastic bag"),
        ("I have some plastic bags", "plastic bag"),  # plural still matches
        ("a soda can", "aluminum can"),  # alias
        ("broken glass bottle", "glass bottle"),
        ("used paper towel", "used paper towel"),  # longer phrase beats "paper"
        ("a glass jar of jam", "glass bottle"),  # "glass jar" beats "jar"
    ],
)
def test_find_item_matches_names_and_aliases(text, name):
    item = waste.find_item(text)
    assert item is not None
    assert item.name == name


@pytest.mark.parametrize("text", ["", "a rubber duck", "candy", "scan"])
def test_find_item_needs_a_whole_phrase(text):
    # Words inside other words ("can" in "candy" or "scan") don't count.
    assert waste.find_item(text) is None


def test_bin_ids_come_from_the_data():
    assert waste.bin_ids() == ["recycling", "organics", "garbage", "ewaste", "hazardous"]


def test_bin_labels_name_the_cart_color_in_words():
    assert waste.bin_label("recycling") == "Recycling (blue cart)"
    assert waste.bin_label("organics") == "Organics (green cart)"
    assert waste.bin_label("garbage") == "Trash cart"  # color not named in the guide


def test_every_item_answer_comes_from_the_data():
    for item in waste.items():
        assert item.bin in waste.bin_ids()
        assert waste.find_item(item.name).name == item.name


def test_dropoff_matching_is_strict():
    # "paint thinner" must not match Kiefer Landfill, which only accepts "paint".
    names = [site["id"] for site in waste.dropoffs_for(["paint thinner"])]
    assert names == []
    assert [site["id"] for site in waste.dropoffs_for(["oil filter"])] == [
        "nars",
        "kiefer",
        "srts",
        "swcc",
    ]
