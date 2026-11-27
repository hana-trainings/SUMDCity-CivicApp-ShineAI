"""Read the numbers from a SMUD bill PDF (SMUD-202, source spec section 6.2).

The file is read from bytes in memory and never saved to disk (NFR-SEC-04).
Only text PDFs work: a scanned (image-only) bill has no text for pdfplumber to read.
"""

import re
from io import BytesIO
from typing import Any

import pdfplumber

# Fewer characters than this means the PDF is probably a scanned image (source 6.2).
MIN_TEXT_CHARS = 20

SCANNED_MESSAGE = "This looks like a scanned bill. Please type your numbers instead."
UNREADABLE_MESSAGE = "I couldn't open that file. Please upload a PDF bill, or type your numbers."
NO_NUMBERS_MESSAGE = (
    "I couldn't find the amount due or the kWh used in that PDF. "
    "Is it a SMUD electricity bill? You can also type your numbers."
)

# Regex rules from source 6.2, tried in order (first match wins).
AMOUNT_LABELS = r"(?:Total Amount Due|Amount Due|Current Charges)"
AMOUNT_PATTERNS = [
    # Best: a "$12.34" shortly after the label. Skips a due date printed in between
    # ("Amount Due 12/15/2026 $145.20" must give 145.20, not 12).
    AMOUNT_LABELS + r"[^$\n]{0,40}\$\s*([0-9,]+\.[0-9]{2})",
    # A plain number right after the label, but never the start of a date like 12/15.
    AMOUNT_LABELS + r"[:\s]*\$?\s*([0-9,]+(?:\.[0-9]{1,2})?)(?![0-9/])",
    r"Total[:\s]*\$?\s*([0-9,]+\.[0-9]{2})",
]
KWH_PATTERNS = [
    r"(?:Total\s+)?(?:Energy|Electricity|kWh)\s*(?:Used|Usage|Consumption)?[:\s]*"
    r"([0-9,]+\.?[0-9]*)\s*kWh",
    r"([0-9,]+\.?[0-9]*)\s*kWh",
    # Number AFTER the unit: "Total kWh used 750".
    r"kWh\s*(?:used|usage)[:\s]*([0-9,]+\.?[0-9]*)\b",
]
# The service-address ZIP is the one that matters. A bill also prints SMUD's own
# PO box ZIP (958xx), so look on the "Service Address" line first, then fall back to
# the first Sacramento-area ZIP, then any ZIP.
ZIP_PATTERNS = [
    r"Service Address[:\s]*[^\n]*?\b(\d{5})(?:-\d{4})?\b",
    r"\b(958\d{2}|956\d{2}|957\d{2})\b",
    r"\b(\d{5})(?:-\d{4})?\b",
]
ADDRESS_PATTERN = (
    r"(?:Service Address|Billing Address|Mailing Address)[:\s]*\n?\s*"
    r"([0-9]+\s+[A-Za-z0-9 .\-]+?)(?:\n|,)"
)
SQFT_PATTERN = r"([0-9,]{3,6})\s*(?:sq\.?\s*ft|square feet)"
MULTIFAMILY_WORDS = r"\b(?:apt|apartment|unit|suite|ste)\b"


class BillPdfError(Exception):
    """The PDF could not be used. The message is safe to show the customer."""


def _first_match(patterns: list[str], text: str) -> str | None:
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return None


def _to_number(raw: str | None) -> float | None:
    if not raw:
        return None
    try:
        return float(raw.replace(",", ""))
    except ValueError:
        return None


def infer_housing_type(text: str) -> str:
    """Guess the housing type from words on the bill.

    "condo" is checked first because a condo address often also has "Unit 4";
    apt / unit / suite then mean multifamily; anything else is single_family.
    """
    lower = text.lower()
    if "condo" in lower:
        return "condo"
    if re.search(MULTIFAMILY_WORDS, lower):
        return "multifamily"
    return "single_family"


def extract_text(file_bytes: bytes) -> str:
    """All page text joined together. Raises BillPdfError if the file is not a PDF."""
    try:
        with pdfplumber.open(BytesIO(file_bytes)) as pdf:
            return "\n".join(page.extract_text() or "" for page in pdf.pages)
    except Exception as error:  # pdfplumber raises several error types for bad files
        raise BillPdfError(UNREADABLE_MESSAGE) from error


def fields_from_text(text: str) -> dict[str, Any]:
    """Pull bill fields out of bill text. Keys are only present when found."""
    fields: dict[str, Any] = {}
    amount = _to_number(_first_match(AMOUNT_PATTERNS, text))
    if amount and amount > 0:
        fields["bill_amount"] = amount
    kwh = _to_number(_first_match(KWH_PATTERNS, text))
    if kwh and kwh > 0:
        fields["kwh_usage"] = kwh
    zip_code = _first_match(ZIP_PATTERNS, text)
    if zip_code:
        fields["zip_code"] = zip_code[:5]
    address = _first_match([ADDRESS_PATTERN], text)
    if address:
        fields["service_address"] = address
    sqft = _to_number(_first_match([SQFT_PATTERN], text))
    if sqft and sqft > 0:
        fields["home_size_sqft"] = int(sqft)
    fields["housing_type"] = infer_housing_type(text)
    return fields


def parse_bill_pdf(file_bytes: bytes) -> dict[str, Any]:
    """Read a bill PDF and return the fields found. Raises BillPdfError with a friendly message.

    Needs at least the amount or the kWh to be useful (source 6.2).
    """
    text = extract_text(file_bytes)
    if len(text.strip()) < MIN_TEXT_CHARS:
        raise BillPdfError(SCANNED_MESSAGE)
    fields = fields_from_text(text)
    if "bill_amount" not in fields and "kwh_usage" not in fields:
        raise BillPdfError(NO_NUMBERS_MESSAGE)
    return fields
