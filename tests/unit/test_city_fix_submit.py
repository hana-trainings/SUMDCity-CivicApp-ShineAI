"""RanchoFix submit and demo receipt tests (CITY-106, NFR-CITY-02, NFR-IMG-02).

Includes the two end-to-end flows: a typed report and a photo report (vision mocked).
"""

import base64
import json
import re
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image
from streamlit.testing.v1 import AppTest

from app.config import routes
from app.models.chat import ChatState
from app.models.city_fix import FixRequest
from app.services.city import city_cases, fix_cases, fix_chat

APP = str(Path(__file__).resolve().parents[2] / "app" / "streamlit_app.py")
ID_PATTERN = re.compile(r"^RCC-\d{8}-[0-9A-F]{6}$")


def talk(state: ChatState, *messages: str) -> ChatState:
    for text in messages:
        state.add_user(text)
        fix_chat.respond(state, text)
    return state


def saved_files(cases_dir: Path) -> list[Path]:
    return sorted(cases_dir.glob("city_*.json")) if cases_dir.exists() else []


def make_photo() -> bytes:
    output = BytesIO()
    Image.new("RGB", (64, 48), "gray").save(output, format="PNG")
    return output.getvalue()


def request(**changes) -> FixRequest:
    values = {"category": "pothole", "description": "Deep hole", "location": "Main St"}
    values |= {"zip_code": "95670", **changes}
    return FixRequest(**values)


def test_end_to_end_typed_pothole_writes_the_file(cases_dir):
    state = talk(
        fix_chat.start(),
        "There is a big pothole on my street",
        "Folsom Blvd and Sunrise Blvd, 95670",
        "Skip",
        "Skip",
        "Skip",
        "Skip",
    )
    assert state.step == "review"
    assert saved_files(cases_dir) == []  # still nothing before Submit
    talk(state, "submit")

    assert state.status == "reported"
    [path] = saved_files(cases_dir)
    record = json.loads(path.read_text(encoding="utf-8"))
    assert ID_PATTERN.match(record["case_id"])
    assert path.name == f"city_{record['case_id']}.json"
    assert record["feature"] == "fix"
    assert record["sent_to_city"] is False
    assert record["category"] == "pothole"
    assert record["department"] == "Public Works"
    assert record["description"] == "There is a big pothole on my street"
    assert record["location"] == "Folsom Blvd and Sunrise Blvd, 95670"
    assert record["zip_code"] == "95670"
    assert record["area_status"] == "inside"
    assert record["contact"] is None
    assert record["photo_attached"] is False
    assert record["saved_at"]

    block = state.messages[-1].block
    assert block["type"] == "fix_receipt"
    assert block["data"]["case_id"] == record["case_id"]
    assert block["data"]["link_url"] == city_cases.connect_url()
    assert ["Department", "Public Works"] in [list(line) for line in block["data"]["lines"]]


def test_end_to_end_photo_report_saves_only_photo_attached(fake_llm, fake_moderation, cases_dir):
    fake_llm.replies.append(
        {"label": "graffiti", "confidence": 0.85, "description": "Spray paint on a sound wall."}
    )
    state = fix_chat.start()
    photo = make_photo()
    fix_chat.handle_photo(state, photo)
    talk(state, "yes", "Sunrise Blvd 95742", "Sound wall", "Sam", "916-555-0100", "submit")

    [path] = saved_files(cases_dir)
    text = path.read_text(encoding="utf-8")
    record = json.loads(text)
    assert record["category"] == "graffiti"
    assert record["description"] == "Spray paint on a sound wall."
    assert record["details"] == {"surface": "Sound wall"}
    assert record["contact"] == {"name": "Sam", "phone_or_email": "916-555-0100"}
    assert record["photo_attached"] is True
    # The photo itself is never saved (NFR-IMG-02).
    jpeg = fix_chat.photo_for_review(state)
    assert base64.b64encode(jpeg).decode("ascii")[:40] not in text
    assert "data:image" not in text
    assert len(text) < 2000


def test_unconfirmed_department_is_marked_in_the_file(cases_dir):
    fix_cases.submit_request(request(category="illegal_dumping", description="Old couch"))
    [path] = saved_files(cases_dir)
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["department"] == "Code Enforcement (Neighborhood Services)"
    assert record["department_to_verify"] is True


def test_shared_zip_is_saved_with_its_note(cases_dir):
    fix_cases.submit_request(request(zip_code="95827"))
    record = json.loads(saved_files(cases_dir)[0].read_text(encoding="utf-8"))
    assert record["area_status"] == "maybe"
    assert record["area_note"].startswith("Part of that ZIP is outside")


@pytest.mark.parametrize(
    "changes",
    [
        {"description": "There is smoke coming out"},
        {"location": "Main St by the downed power line"},
        {"contact_name": "someone is hurt"},
        {"details": {"what": "a car crash"}},
    ],
)
def test_no_file_when_any_field_is_an_emergency(cases_dir, changes):
    with pytest.raises(fix_cases.EmergencyFound):
        fix_cases.submit_request(request(**changes))
    assert saved_files(cases_dir) == []


def test_no_file_when_outside_the_city(cases_dir):
    with pytest.raises(fix_cases.OutsideCity, match="isn't in Rancho Cordova"):
        fix_cases.submit_request(request(zip_code="95814"))
    assert saved_files(cases_dir) == []


def test_chat_submit_rechecks_the_city_area(cases_dir):
    state = talk(fix_chat.start(), "pothole", "Deep hole", "Main St 95670")
    while state.step != "review":
        talk(state, "Skip")
    state.fields["zip_code"] = "95814"  # pretend the ZIP changed after the check
    talk(state, "submit")
    assert saved_files(cases_dir) == []
    assert state.step == "location"
    assert "isn't in Rancho Cordova" in state.messages[-1].content


def test_chat_submit_rechecks_safety(cases_dir):
    state = talk(fix_chat.start(), "pothole", "Deep hole", "Main St 95670")
    while state.step != "review":
        talk(state, "Skip")
    state.fields["description"] = "sinkhole"  # defense in depth: re-checked at submit
    talk(state, "submit")
    assert state.status == "emergency"
    assert saved_files(cases_dir) == []


def test_after_saving_the_chat_points_to_start_over(cases_dir):
    state = talk(fix_chat.start(), "pothole", "Deep hole", "Main St 95670")
    while state.step != "review":
        talk(state, "Skip")
    talk(state, "submit", "pothole")
    assert "Start over" in state.messages[-1].content
    assert len(saved_files(cases_dir)) == 1


def test_page_shows_the_demo_receipt_with_connect_link(cases_dir):
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    at.switch_page(routes.CITY_FIX).run()
    for text in ["pothole", "Deep hole", "Main St 95670", "Skip", "Skip", "Skip", "Skip"]:
        at.chat_input[0].set_value(text).run()
    at.chat_input[0].set_value("Submit request").run()
    assert not at.exception, at.exception
    bodies = " ".join(element.proto.body for element in at.get("html"))
    assert "Demo reference number" in bodies
    assert re.search(r"RCC-\d{8}-[0-9A-F]{6}", bodies)
    assert any("not** sent to the City" in caption.value for caption in at.caption)
    buttons = [element.proto.label for element in at.get("link_button")]
    assert "Rancho Cordova Connect" in buttons
    assert len(saved_files(cases_dir)) == 1
    # The saved JSON can be downloaded from the receipt (the hosted demo has no file access).
    labels = [element.proto.label for element in at.get("download_button")]
    assert "Download case file (JSON)" in labels


def test_receipt_carries_the_exact_saved_json(cases_dir):
    receipt = fix_cases.submit_request(request())
    [path] = saved_files(cases_dir)
    assert receipt.case_file == path.name
    assert receipt.case_json == path.read_text(encoding="utf-8")
    assert json.loads(receipt.case_json)["case_id"] == receipt.case_id
