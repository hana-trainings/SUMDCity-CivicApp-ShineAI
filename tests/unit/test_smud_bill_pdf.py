"""SMUD-202: reading a bill PDF. PDFs are built by hand here, so no extra packages."""

import pytest

from app.services.smud import bill_chat, bill_pdf


def make_pdf(lines: list[str]) -> bytes:
    """A tiny valid one-page PDF with Helvetica text lines (empty list = no text)."""

    def escape(text: str) -> str:
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    shown = " ".join(f"({escape(line)}) Tj T*" for line in lines)
    content = f"BT /F1 12 Tf 72 720 Td 14 TL {shown} ET"
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        "/Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(content)} >>\nstream\n{content}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    pdf = b"%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf += f"{number} 0 obj\n{body}\nendobj\n".encode("latin-1")
    xref_at = len(pdf)
    pdf += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    pdf += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    pdf += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n".encode()
    pdf += f"startxref\n{xref_at}\n%%EOF\n".encode()
    return pdf


BILL_LINES = [
    "SMUD Residential Electric Bill",
    "Service Address: 1234 Capitol Mall, Sacramento CA 95814",
    "Total Energy Used: 750 kWh",
    "Total Amount Due: $145.00",
]


def test_text_pdf_gives_amount_kwh_and_zip():
    fields = bill_pdf.parse_bill_pdf(make_pdf(BILL_LINES))
    assert fields["bill_amount"] == 145.0
    assert fields["kwh_usage"] == 750.0
    assert fields["zip_code"] == "95814"
    assert fields["housing_type"] == "single_family"


def test_scanned_pdf_fails_clearly():
    with pytest.raises(bill_pdf.BillPdfError) as error:
        bill_pdf.parse_bill_pdf(make_pdf([]))
    assert str(error.value) == "This looks like a scanned bill. Please type your numbers instead."


def test_not_a_pdf_fails_clearly():
    with pytest.raises(bill_pdf.BillPdfError, match="couldn't open"):
        bill_pdf.parse_bill_pdf(b"this is not a pdf at all")


def test_pdf_without_amount_or_kwh_is_refused():
    with pytest.raises(bill_pdf.BillPdfError, match="amount due or the kWh"):
        bill_pdf.parse_bill_pdf(make_pdf(["Thank you for being a SMUD customer since 2010."]))


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1200 J St Apt 4B Sacramento", "multifamily"),
        ("500 Main St Suite 210", "multifamily"),
        ("88 River Condos Unit 3", "condo"),
        ("1234 Capitol Mall", "single_family"),
        ("Community event", "single_family"),  # "unit" only as a whole word
    ],
)
def test_housing_inference(text, expected):
    assert bill_pdf.infer_housing_type(text) == expected


def test_sqft_and_kwh_number_formats():
    fields = bill_pdf.fields_from_text("Usage 1,250 kWh  Home 1,600 sq ft  Amount Due $210.55")
    assert fields["kwh_usage"] == 1250 and fields["home_size_sqft"] == 1600
    assert fields["bill_amount"] == 210.55


def test_handle_pdf_shows_values_and_assumed_defaults():
    state = bill_chat.start()
    lines = [
        *BILL_LINES[:1],
        "Service Address: 1200 J St Apt 4, Sacramento CA 95814",
        *BILL_LINES[2:],
    ]
    bill_chat.handle_pdf(state, make_pdf(lines))
    message = state.messages[-1]
    assert state.step == "confirm" and state.status == "collecting"
    assert state.fields["housing_type"] == "multifamily"
    assert state.fields["home_size_sqft"] == 900 and state.fields["occupants"] == 2  # seed defaults
    assert set(state.data["assumed"]) == {"home_size_sqft", "occupants"}
    assert "*(assumed)*" in message.content and "750 kWh" in message.content
    assert [c.value for c in message.choices] == ["yes", "change"]
    assert not any(m.block for m in state.messages)  # results only after confirming

    state.add_user("Change something")
    bill_chat.respond(state, "change")
    assert "What should I fix?" in state.messages[-1].content
    state.add_user("it's a condo")
    bill_chat.respond(state, "it's a condo")
    assert state.fields["home_size_sqft"] == 1100  # assumed values follow the new type
    assert state.step == "confirm"
    bill_chat.respond(state, "yes")
    assert state.status == "reported"
    assert state.messages[-1].block["data"]["housing_type"] == "condo"


def test_handle_pdf_asks_for_missing_zip_then_confirms():
    state = bill_chat.start()
    bill_chat.handle_pdf(state, make_pdf(["Electricity Usage: 640 kWh", "Amount Due $99.10"]))
    assert state.step == "zip_code"
    assert "not found" in state.messages[-1].content
    bill_chat.respond(state, "95816")
    assert state.step == "confirm"


def test_handle_pdf_scanned_shows_soft_message():
    state = bill_chat.start()
    bill_chat.handle_pdf(state, make_pdf([]))
    assert "scanned bill" in state.messages[-1].content
    assert state.fields == {}


def test_new_pdf_after_results_starts_a_new_comparison():
    state = bill_chat.start()
    bill_chat.respond(state, bill_chat.DEMO_STARTER)
    bill_chat.handle_pdf(state, make_pdf(BILL_LINES))
    assert state.status == "collecting" and state.step == "confirm"
    assert state.fields["occupants"] == 3  # default, not the 4 typed for the old bill
