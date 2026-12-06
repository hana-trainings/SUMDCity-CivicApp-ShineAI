"""CITY-409: edit and download the draft."""

from datetime import date

from app.services.city import grant_chat, grants
from app.services.city.contacts import CONFIRM_LINE, contact

DRAFT = "## Summary\nOur original text."


def test_export_uses_the_edited_text_plus_program_contact_and_confirm_line():
    ceif = grants.get_program("ceif")
    edited = "## Summary\nWe changed this line ourselves."
    text = grants.draft_markdown(ceif, "Park Mural", edited, date(2026, 12, 6))
    assert text.startswith("# Proposal draft: Park Mural")
    assert f"Program: {ceif.name}" in text
    assert "**Draft, review before submitting.**" in text
    assert "We changed this line ourselves." in text
    assert "Our original text." not in text
    assert contact("ceif_grants")["email"] in text
    assert text.rstrip().endswith(CONFIRM_LINE)


def test_file_name_per_program():
    block = grants.draft_block(grants.get_program("micro_grant"), {}, DRAFT, True, 3)
    assert block["file_name"] == "proposal-draft-micro-grant.md"


def test_write_it_again_and_shorter(fake_llm, fake_moderation):
    fake_llm.replies.extend(["## Summary\nFirst.", "## Summary\nSecond.", "## Summary\nShort."])
    state = grant_chat.start()
    grant_chat.respond(state, "program:ceif")
    grant_chat.respond(state, grant_chat.WRITE_PROPOSAL)
    for answer in ["Park Mural", "Neighbors", "Paint a mural", "Skip"]:
        grant_chat.respond(state, answer)
    grant_chat.respond(state, grant_chat.WRITE_AGAIN)
    assert state.messages[-1].block["text"] == "## Summary\nSecond."
    grant_chat.respond(state, grant_chat.SHORTER)
    assert state.messages[-1].block["text"] == "## Summary\nShort."
    assert "under 300 words" in fake_llm.calls[2][0]["content"]
