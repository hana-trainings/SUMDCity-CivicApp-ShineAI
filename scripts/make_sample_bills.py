"""Make sample SMUD bill PDFs for trying the Bill comparison upload (SMUD-202).

The bills are fake demo data: made-up names, addresses and account numbers.
PDFs are built by hand (same method as tests/unit/test_smud_bill_pdf.py),
so no extra packages are needed.

Run from the project root:  python scripts/make_sample_bills.py
Output: docs/samples/bills/*.pdf
"""

from pathlib import Path

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "docs" / "samples" / "bills"

# Lines every bill shares. SMUD's PO box ZIP (95852) is on purpose: the parser
# must pick the Service Address ZIP, not this one.
HEADER = [
    "SMUD Residential Electric Bill",
    "Sacramento Municipal Utility District",
    "PO Box 15555, Sacramento CA 95852",
    "",
]
FOOTER = ["", "DEMO BILL - sample data for the Civic App, not a real SMUD bill."]

# file name -> bill lines. Each one shows a different upload case.
SAMPLE_BILLS: dict[str, list[str]] = {
    "01-single-family-95814.pdf": [
        *HEADER,
        "Customer: Alex Rivera",
        "Account Number: 0000-1111-2222",
        "Service Address: 1234 Sample Lane, Sacramento CA 95814",
        "Billing Period: 10/01/2026 - 10/31/2026",
        "",
        "Total Energy Used: 750 kWh",
        "Home Size: 1,600 sq ft",
        "Total Amount Due 11/20/2026 $145.00",
        *FOOTER,
    ],
    "02-apartment-95670.pdf": [
        *HEADER,
        "Customer: Jordan Lee",
        "Account Number: 0000-3333-4444",
        "Service Address: 2200 Demo Ave Apt 12, Rancho Cordova CA 95670",
        "Billing Period: 10/01/2026 - 10/31/2026",
        "",
        "Electricity Usage: 420 kWh",
        "Amount Due: $78.35",
        *FOOTER,
    ],
    "03-condo-95742.pdf": [
        *HEADER,
        "Customer: Sam Patel",
        "Account Number: 0000-5555-6666",
        "Service Address: 88 Example Condos Unit 3, Rancho Cordova CA 95742",
        "Billing Period: 10/01/2026 - 10/31/2026",
        "",
        "Total Energy Used: 560 kWh",
        "Home Size: 1,100 sq ft",
        "Total Amount Due: $102.80",
        *FOOTER,
    ],
    "04-high-usage-95827.pdf": [
        *HEADER,
        "Customer: Casey Morgan",
        "Account Number: 0000-7777-8888",
        "Service Address: 9876 Test Court, Sacramento CA 95827",
        "Billing Period: 07/01/2026 - 07/31/2026",
        "",
        "Total Energy Used: 1,850 kWh",
        "Home Size: 2,400 sq ft",
        "Total Amount Due: $412.60",
        *FOOTER,
    ],
    # No service address: the chat should ask for the ZIP.
    "05-missing-zip.pdf": [
        "SMUD Residential Electric Bill",
        "Customer: Taylor Kim",
        "Electricity Usage: 640 kWh",
        "Amount Due $99.10",
        *FOOTER,
    ],
    # No text at all: looks like a scanned bill, so the app asks the user to type numbers.
    "06-scanned-no-text.pdf": [],
    # Text but no amount or kWh: the app says it is not a usable SMUD bill.
    "07-not-a-bill.pdf": [
        "Thank you for being a SMUD customer since 2010.",
        "Visit smud.org for energy saving tips.",
    ],
}


def make_pdf(lines: list[str]) -> bytes:
    """A tiny valid one-page PDF with Helvetica text lines (empty list = no text)."""

    def escape(text: str) -> str:
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    shown = " ".join(f"({escape(line)}) Tj T*" for line in lines)
    content = f"BT /F1 12 Tf 72 720 Td 16 TL {shown} ET"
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


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for file_name, lines in SAMPLE_BILLS.items():
        (OUTPUT_DIR / file_name).write_bytes(make_pdf(lines))
        print(f"saved {OUTPUT_DIR / file_name}")


if __name__ == "__main__":
    main()
