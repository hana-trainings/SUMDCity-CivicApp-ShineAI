"""RanchoGreen chat flow (CITY-201 to CITY-204). Offline: OpenAI is always mocked."""

import pytest

from app.services.city import green_chat


def chat(*messages: str):
    state = green_chat.start()
    for text in messages:
        state.add_user(text)  # the chat panel adds the user message before respond()
        green_chat.respond(state, text)
    return state


def last(state):
    return state.messages[-1]


def labels(message):
    return [choice.label for choice in message.choices]


def test_greeting_offers_the_four_starter_chips():
    state = green_chat.start()
    assert labels(last(state)) == ["Pizza box", "Battery", "Old phone", "Plastic bag"]
    assert last(state).content.endswith("?")


@pytest.mark.parametrize(
    ("text", "bin_words"),
    [
        ("Pizza box", "Organics (green cart)"),
        ("plastic bag", "Trash cart"),
        ("I have an empty soda bottle", "Recycling (blue cart)"),
    ],
)
def test_known_items_answer_from_data_without_ai(fake_llm, text, bin_words):
    # fake_llm has no replies queued: any AI call would raise, so the answer must be data-only.
    state = chat(text)
    assert bin_words in last(state).content
    assert fake_llm.calls == []


def test_known_item_works_without_an_openai_key():
    state = chat("milk jug")
    assert "Recycling (blue cart)" in last(state).content
    assert "Rinse it" in last(state).block["tip"]
