"""Tests for the vision helper (CITY-003). OpenAI is mocked with the fake_llm fixture."""

import base64

import pytest
from streamlit.testing.v1 import AppTest

from app.services import llm, vision

LABELS = ["pothole", "sidewalk", "graffiti", "illegal_dumping"]
PHOTO = b"\xff\xd8\xff fake jpeg bytes"


def classify():
    return vision.classify_image(PHOTO, LABELS, "Which street problem is this?")


def test_confident_label_from_the_list(fake_llm):
    fake_llm.replies.append(
        {"label": "pothole", "confidence": 0.92, "description": "A hole in the road."}
    )
    result = classify()
    assert result.label == "pothole"
    assert result.confidence == pytest.approx(0.92)
    assert result.description == "A hole in the road."
    assert not result.unsure
    assert not result.failed


def test_sends_the_photo_as_a_data_url_with_the_labels(fake_llm):
    fake_llm.replies.append({"label": "graffiti", "confidence": 0.8, "description": "Paint."})
    classify()
    system, user = fake_llm.calls[0]
    assert "Which street problem is this?" in system["content"]
    assert '"illegal_dumping"' in system["content"]
    assert "license plates" in system["content"]
    image_part = user["content"][1]
    expected = "data:image/jpeg;base64," + base64.b64encode(PHOTO).decode("ascii")
    assert image_part == {"type": "image_url", "image_url": {"url": expected}}


@pytest.mark.parametrize("label", ["cat", "selfie", "", None, "potholes"])
def test_label_outside_the_list_becomes_unknown(fake_llm, label):
    fake_llm.replies.append({"label": label, "confidence": 0.99, "description": "A cat."})
    result = classify()
    assert result.label == "unknown"
    assert result.unsure


def test_label_match_ignores_case_and_spaces(fake_llm):
    fake_llm.replies.append({"label": " Graffiti ", "confidence": 0.7, "description": ""})
    assert classify().label == "graffiti"


@pytest.mark.parametrize(("confidence", "unsure"), [(0.59, True), (0.6, False), ("high", True)])
def test_low_confidence_is_unsure(fake_llm, confidence, unsure):
    fake_llm.replies.append({"label": "sidewalk", "confidence": confidence, "description": ""})
    result = classify()
    assert result.label == "sidewalk"
    assert result.unsure is unsure


def test_api_error_falls_back_to_unknown(fake_llm):
    fake_llm.replies.append(RuntimeError("network down"))
    result = classify()
    assert (result.label, result.failed, result.unsure) == ("unknown", True, True)


def test_bad_json_falls_back_to_unknown(fake_llm):
    fake_llm.replies.append("not json at all")
    assert classify().failed


def test_no_api_key_falls_back_without_calling_openai():
    assert not llm.is_configured()
    result = classify()
    assert (result.label, result.failed) == ("unknown", True)


def _photo_app() -> None:
    from app.components.photo import photo_input

    photo_input("test_photo")


def test_photo_input_renders_tabs_and_reminder():
    at = AppTest.from_function(_photo_app, default_timeout=30)
    at.run()
    assert not at.exception, at.exception
    assert at.expander[0].label == "Add a photo"
    assert [tab.label for tab in at.tabs] == ["Take photo", "Upload photo"]
    assert any("faces or license plates" in caption.value for caption in at.caption)
