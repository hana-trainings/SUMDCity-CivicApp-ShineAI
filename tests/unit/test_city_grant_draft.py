"""CITY-408: draft proposal writer (mocked LLM)."""

import json

from app.services.city import grant_chat, grants

ANSWERS = [
    "Kids Soccer Day",
    "Kids ages 8 to 12",
    "A free soccer clinic in the park",
    "$2,000 for balls",
]
SAFE_DRAFT = (
    "## Summary\nKids Soccer Day is a free clinic.\n\n"
    "## Community need\nKids need places to play.\n\n"
    "## Project plan\nA clinic in the park.\n\n## Budget overview\n$2,000 for balls.\n\n"
    "## How we'll measure success\nWe will count players."
)


def run_draft(state):
    grant_chat.respond(state, grant_chat.WRITE_PROPOSAL)
    grant_chat.respond(state, "program:micro_grant")
    for answer in ANSWERS:
        grant_chat.respond(state, answer)


def test_four_questions_one_per_turn():
    state = grant_chat.start()
    grant_chat.respond(state, grant_chat.WRITE_PROPOSAL)
    assert "Which program" in state.messages[-1].content
    grant_chat.respond(state, "program:micro_grant")
    asked = []
    for answer in ANSWERS:
        asked.append(state.messages[-1].content)
        grant_chat.respond(state, answer)
    assert [text for _, text in grants.DRAFT_QUESTIONS] == asked


def test_prompt_holds_only_allowed_facts(fake_llm, fake_moderation):
    fake_llm.replies.append(SAFE_DRAFT)
    state = grant_chat.start()
    run_draft(state)
    sent = json.loads(fake_llm.calls[0][1]["content"])
    assert set(sent) == {"program", "program_categories", "answers"}
    assert sent["answers"]["project_name"] == "Kids Soccer Day"
    block = state.messages[-1].block
    assert block["type"] == "grant_draft"
    assert block["label"] == "Draft, review before submitting"
    assert block["text"] == SAFE_DRAFT


def test_invented_amount_falls_back_to_the_outline(fake_llm, fake_moderation):
    fake_llm.replies.append(SAFE_DRAFT.replace("$2,000", "$9,500"))
    state = grant_chat.start()
    run_draft(state)
    text = state.messages[-1].block["text"]
    assert "$9,500" not in text
    assert "## Summary\nKids Soccer Day" in text  # the outline from the user's own words


def test_promise_of_funding_falls_back(fake_llm, fake_moderation):
    fake_llm.replies.append(SAFE_DRAFT + "\n\nYou will receive this grant.")
    state = grant_chat.start()
    run_draft(state)
    assert "You will receive" not in state.messages[-1].block["text"]


def test_no_key_gives_an_outline_with_every_heading():
    state = grant_chat.start()
    run_draft(state)
    block = state.messages[-1].block
    for heading in grants.DRAFT_HEADINGS:
        assert f"## {heading}" in block["text"]
    assert block["note"]


def test_flagged_answers_get_no_draft(fake_llm, fake_moderation):
    fake_moderation.flagged = True
    state = grant_chat.start()
    run_draft(state)
    assert "I can only help with City grants" in state.messages[-1].content
    assert fake_llm.calls == []
