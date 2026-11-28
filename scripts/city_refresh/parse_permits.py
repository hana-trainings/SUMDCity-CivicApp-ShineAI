"""Read permit facts from the City pages (CITY-702).

Everything that turns text into values is a PURE function (text or table rows in, values out), so
the tests use small hand-written samples instead of real City PDFs. Only pdf_text() and
chart_rows_from_pdf() touch pdfplumber.

Parsing is label-anchored (doc 06 B4): a value is read next to its project name or label, never by
its position on the page. Anything missing or unclear comes back as "not found", never a guess.
"""

import io
import re
from dataclasses import dataclass

import pdfplumber
from bs4 import BeautifulSoup

CITY_BASE_URL = "https://www.cityofranchocordova.org"

# City document links look like /home/showpublisheddocument/{id}/{version}.
DOCUMENT_PATH = r"/home/showpublisheddocument/\d+/\d+"
DOCUMENT_LINK = re.compile(
    r"\((?:https?://(?:www\.)?cityofranchocordova\.org)?(" + DOCUMENT_PATH + r")\)"
)
DOCUMENT_ID = re.compile(r"/home/showpublisheddocument/(\d+)/(\d+)")

# PDFs printed from a browser may show these characters instead of a plain apostrophe or quote.
# "\ufffd" is the replacement character some PDFs give for a curly apostrophe (e.g. "ADU's").
APOSTROPHES = "\u2018\u2019\u02bc\u00b4`\ufffd"
DASHES = "\u2010\u2011\u2012\u2013\u2014\u2212"


# ---------------------------------------------------------------- text helpers (shared)


def clean_text(text: str) -> str:
    """Collapse whitespace and newlines, and use plain apostrophes, quotes and dashes."""
    for char in APOSTROPHES:
        text = text.replace(char, "'")
    for char in DASHES:
        text = text.replace(char, "-")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", text).strip()


def normalize_label(text: str) -> str:
    """Compare labels this way: cleaned and upper case ("ADU\ufffds" == "ADU's")."""
    return clean_text(text).upper()


def pdf_text(pdf_bytes: bytes) -> str:
    """All text of a PDF, page after page."""
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def unwrap_view_source(html: str) -> str:
    """A page saved from the browser's "view source" window holds the real HTML as TEXT.

    Chrome marks those saves with class="html-tag"; we take the text back out and parse that.
    """
    soup = BeautifulSoup(html, "html.parser")
    if soup.find(class_="html-tag"):
        return soup.get_text()
    return html


def html_text(html: str) -> str:
    """The visible text of an HTML page, one block per line."""
    soup = BeautifulSoup(unwrap_view_source(html), "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    return soup.get_text("\n")


def page_text(content: bytes, kind: str) -> str:
    """Text of a fetched or saved page, PDF or HTML."""
    if kind == "pdf":
        return pdf_text(content)
    return html_text(content.decode("utf-8", errors="replace"))


def join_wrapped_links(text: str) -> str:
    """Put back links that a PDF print broke over two lines.

    "(https://site/apply-for-a-\\nlicense)" becomes "(https://site/apply-for-a-license)".
    Browsers break long links at a "/" or "-", so the two halves join with no space.
    """
    pattern = re.compile(r"\(((?:https?://|/)[^()\s]*)\n([^()\s]*\))")
    previous = None
    while previous != text:
        previous = text
        text = pattern.sub(r"(\1\2", text)
    return text


def full_url(path_or_url: str) -> str:
    """'/home/...' -> 'https://www.cityofranchocordova.org/home/...'; full URLs stay as they are."""
    if path_or_url.startswith("/"):
        return CITY_BASE_URL + path_or_url
    return path_or_url


def html_links(html: str) -> list[tuple[str, str]]:
    """(link text, full URL) for every link in an HTML page."""
    soup = BeautifulSoup(unwrap_view_source(html), "html.parser")
    links = []
    for anchor in soup.find_all("a", href=True):
        links.append((clean_text(anchor.get_text(" ")), full_url(anchor["href"].strip())))
    return links


# ---------------------------------------------------------------- "Do I Need a Permit?" chart


@dataclass
class ChartValue:
    """One answer from the chart."""

    label: str  # the row label as printed, cleaned
    permit_required: str  # "yes", "no" or "depends"
    condition: str  # "" for a plain YES / NO, else e.g. "if under 7' high"
    cell: str  # the whole answer cell, cleaned, e.g. "NO, if under 7' high"


@dataclass
class ChartLookup:
    """The result of looking up one project's row: a value, or why there is none."""

    value: ChartValue | None
    problem: str = ""  # e.g. "not on the chart" or "2 rows match"


def chart_rows_from_pdf(pdf_bytes: bytes) -> list[list[str]]:
    """Every table row of the chart PDF. pdfplumber reads the two-column chart cleanly."""
    rows: list[list[str]] = []
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables():
                rows.extend([cell or "" for cell in row] for row in table)
    return rows


def read_permit_cell(cell: str) -> tuple[str, str] | None:
    """Turn an answer cell into (permit_required, condition), or None if it is unclear.

    "YES" -> ("yes", ""); "NO" -> ("no", ""); "NO, if 7' high" -> ("depends", "if 7' high")
    """
    text = clean_text(cell)
    match = re.fullmatch(r"(YES|NO)\b[\s,;:.-]*(.*)", text, flags=re.IGNORECASE)
    if not match:
        return None
    answer, condition = match.group(1).lower(), match.group(2).strip()
    if not condition:
        return answer, ""
    # A second YES/NO in the condition ("YES / NO") is unclear; don't guess.
    if re.search(r"\b(YES|NO)\b", condition):
        return None
    # "NO, if ..." or "NO, less than ...": the answer depends on the condition.
    return "depends", condition


def chart_entries(rows: list[list[str]]) -> list[tuple[str, str]]:
    """(label, answer cell) for every project row; skips the title and header rows."""
    entries = []
    for row in rows:
        cells = [clean_text(cell) for cell in row if cell and clean_text(cell)]
        if len(cells) < 2:
            continue  # title row like "Do I Need a Permit?"
        label, answer = cells[0], cells[1]
        if normalize_label(answer) == "PERMIT REQUIRED?":
            continue  # header row, repeated on each page
        entries.append((label, answer))
    return entries


def label_matches(row_label: str, wanted: str) -> bool:
    """Exact match, or the row adds a note in brackets: "DECK (Small)" matches "DECK"."""
    row, target = normalize_label(row_label), normalize_label(wanted)
    return row == target or row.startswith(target + " (")


def find_chart_row(rows: list[list[str]], chart_label: str) -> ChartLookup:
    """Find the row for one chart_label and read its answer."""
    matches = [
        (label, cell) for label, cell in chart_entries(rows) if label_matches(label, chart_label)
    ]
    exact = [m for m in matches if normalize_label(m[0]) == normalize_label(chart_label)]
    if len(exact) == 1:
        matches = exact
    if not matches:
        return ChartLookup(None, "not on the chart")
    if len(matches) > 1:
        return ChartLookup(None, f"{len(matches)} rows match")
    label, cell = matches[0]
    answer = read_permit_cell(cell)
    if answer is None:
        return ChartLookup(None, f'unclear answer "{cell}"')
    return ChartLookup(ChartValue(label, answer[0], answer[1], cell))


def unmatched_chart_labels(rows: list[list[str]], known_labels: list[str]) -> list[str]:
    """Chart rows that no project points to: reported as "New on City site", never created."""
    return [
        label
        for label, _cell in chart_entries(rows)
        if not any(label_matches(label, known) for known in known_labels)
    ]


def numbers_in(text: str) -> set[str]:
    """The numbers in a text, without commas: "10%, or 1,000 SF" -> {"10", "1000"}."""
    return {number.replace(",", "") for number in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


# ---------------------------------------------------------------- Forms and Resources page


@dataclass
class FormLink:
    name: str
    url: str  # full https URL


def _is_code_only(text: str) -> bool:
    """True for text that is only a form code in brackets, like "(RCB1041)"."""
    return bool(re.fullmatch(r"\([^()]*\)", text))


def form_links_from_text(text: str) -> list[FormLink]:
    """Forms from the PDF print of the Forms page.

    Each form prints as its name followed by the link in brackets, either on one line
    ("Reroof - Residential Permit (/home/...)") or with the link on the next line.
    A long name can also wrap so only its code is left before the link, for example
    a line ending "...Activity" and then "(RCB1041) (/home/...)".
    """
    links: list[FormLink] = []
    previous_line = ""  # the last line that was not a link line
    for raw_line in join_wrapped_links(text).splitlines():
        line = clean_text(raw_line)
        match = DOCUMENT_LINK.search(line)
        if not match:
            previous_line = line
            continue
        before = line[: match.start()].strip()
        if not before or _is_code_only(before):
            before = f"{previous_line} {before}".strip()
        if before and before != "-":
            links.append(FormLink(clean_text(before), full_url(match.group(1))))
        previous_line = ""
    return links


def form_links_from_html(html: str) -> list[FormLink]:
    """Forms from the HTML of the Forms page: every link to a City document."""
    return [
        FormLink(name, url)
        for name, url in html_links(html)
        if re.search(DOCUMENT_PATH, url) and name and not name.startswith("/home/")
    ]


def form_links(content: bytes, kind: str) -> list[FormLink]:
    """Forms from a fetched or saved Forms page (PDF print preferred, HTML also works)."""
    if kind == "pdf":
        return form_links_from_text(pdf_text(content))
    return form_links_from_html(content.decode("utf-8", errors="replace"))


def document_id(url: str) -> tuple[str, str] | None:
    """(document id, version) from a City document link, or None for other links."""
    match = DOCUMENT_ID.search(url)
    return (match.group(1), match.group(2)) if match else None


def links_named(links: list[FormLink], name: str) -> list[str]:
    """The different URLs published under one form name (normally exactly one)."""
    urls: list[str] = []
    for link in links:
        if normalize_label(link.name) == normalize_label(name) and link.url not in urls:
            urls.append(link.url)
    return urls


def links_with_document_id(links: list[FormLink], doc_id: str) -> list[str]:
    """The different URLs on the page for the same City document id (any version)."""
    urls: list[str] = []
    for link in links:
        found = document_id(link.url)
        if found and found[0] == doc_id and link.url not in urls:
            urls.append(link.url)
    return urls


# ---------------------------------------------------------------- Building and Safety page


def link_after_label(text: str, label: str) -> str | None:
    """The link printed right after a label in a PDF print: "Rancho Cordova Online (https://...)"."""
    pattern = re.escape(label).replace(r"\ ", r"\s+") + r"\s*\((https://[^()\s]+)\)"
    match = re.search(pattern, join_wrapped_links(text), flags=re.IGNORECASE)
    return match.group(1) if match else None


def link_for_label(content: bytes, kind: str, label: str) -> str | None:
    """The URL of the link called `label` on a fetched or saved page, or None."""
    if kind == "pdf":
        return link_after_label(pdf_text(content), label)
    wanted = normalize_label(label)
    links = html_links(content.decode("utf-8", errors="replace"))
    urls = {url for name, url in links if normalize_label(name) == wanted}
    # Two different links with the same text are unclear: report "not found" instead of guessing.
    return urls.pop() if len(urls) == 1 else None
