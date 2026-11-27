"""Bill text edge cases found in review: due dates, SMUD's PO box ZIP, kWh word order."""

from app.services.smud.bill_pdf import fields_from_text

PO_BOX_BILL = (
    "SMUD PO Box 15555 Sacramento CA 95852\n"
    "Service address: 123 Oak St, Elk Grove CA 95758\n"
    "Amount Due 12/15/2026 $145.20\n"
    "Total kWh used 750\n"
)


def test_due_date_is_not_read_as_the_amount():
    assert fields_from_text(PO_BOX_BILL)["bill_amount"] == 145.20


def test_service_address_zip_beats_smud_po_box_zip():
    assert fields_from_text(PO_BOX_BILL)["zip_code"] == "95758"


def test_kwh_after_the_unit_is_found():
    assert fields_from_text(PO_BOX_BILL)["kwh_usage"] == 750


def test_simple_bill_still_works():
    text = "Amount due: $98.40  Due date 12/15/2026  Energy usage 612 kWh  ZIP 95816"
    fields = fields_from_text(text)
    assert fields["bill_amount"] == 98.40
    assert fields["kwh_usage"] == 612
    assert fields["zip_code"] == "95816"


def test_amount_without_dollar_sign():
    assert fields_from_text("Total Amount Due 87.15\n")["bill_amount"] == 87.15
