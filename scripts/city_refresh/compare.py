"""Compare what the City pages say with the JSON, and validate every change (CITY-703, doc 06 §6).

Nothing here writes files. Each function returns Findings: the changes (each one either allowed or
blocked with a reason), values that were not found, and notes for the trainer.

How exempt_when is compared: the JSON holds a friendly rewrite of the chart text ("No permit if
it is under 7 feet high."), not the chart's own words ("NO, if under 7' high"). Comparing words
would "change" the friendly text on every run, so we compare the NUMBERS in the condition (7, 120,
10 and 1,000). Only when the numbers differ is exempt_when rewritten from the chart, for review.
"""

import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

from scripts.city_refresh.fetch import CITY_HOSTS
from scripts.city_refresh.parse_contacts import (
    ADDRESS_PLACES,
    CONTACT_LABELS,
    find_contact,
    find_street_address,
)
from scripts.city_refresh.parse_permits import (
    DOCUMENT_PATH,
    ChartValue,
    FormLink,
    document_id,
    find_chart_row,
    links_named,
    links_with_document_id,
    normalize_label,
    numbers_in,
    unmatched_chart_labels,
)

PERMIT_VALUES = {"yes", "no", "depends"}
MAX_EXEMPT_LENGTH = 200
CODE_HOSTS = {"codepublishing.com", "www.codepublishing.com"}


@dataclass
class Change:
    """One field that differs between the City page and the JSON."""

    file: str  # "permits.json" or "city_contacts.json"
    section: str  # "project", "shared" or "contact"
    entry_id: str  # project id or contact key ("" for shared)
    field: str
    old: Any
    new: Any
    source_url: str
    note: str = ""  # extra detail, e.g. "document updated (new version)"
    blocked: str = ""  # why it must not be written; "" means allowed

    @property
    def where(self) -> str:
        if self.section == "project":
            return f"projects[{self.entry_id}].{self.field}"
        if self.section == "contact":
            return f"contacts.{self.entry_id}.{self.field}"
        return f"shared.{self.field}"


@dataclass
class Findings:
    changes: list[Change] = field(default_factory=list)
    not_found: list[str] = field(default_factory=list)
    new_on_site: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def add(self, other: "Findings") -> None:
        self.changes.extend(other.changes)
        self.not_found.extend(other.not_found)
        self.new_on_site.extend(other.new_on_site)
        self.notes.extend(other.notes)

    @property
    def allowed(self) -> list[Change]:
        return [change for change in self.changes if not change.blocked]

    @property
    def blocked(self) -> list[Change]:
        return [change for change in self.changes if change.blocked]


def project_change(
    pid: str, field_name: str, old: Any, new: Any, source_url: str, blocked: str = ""
) -> Change:
    """A change to one field of one project in permits.json."""
    return Change(
        file="permits.json",
        section="project",
        entry_id=pid,
        field=field_name,
        old=old,
        new=new,
        source_url=source_url,
        blocked=blocked,
    )


# ---------------------------------------------------------------- validation rules (doc 06 §6)


def url_problem(url: str) -> str:
    """'' when the URL is allowed, else why not. Lookalike sites are refused."""
    parsed = urlparse(url)
    host = parsed.hostname or ""
    if parsed.scheme != "https":
        return "not an https link"
    if host in CITY_HOSTS:
        return ""
    if host in CODE_HOSTS and parsed.path.startswith("/CA/RanchoCordova"):
        return ""
    return f"not on cityofranchocordova.org ({host or 'no host'})"


def form_url_problem(url: str) -> str:
    """Form links must be City documents stored exactly as published."""
    problem = url_problem(url)
    if problem:
        return problem
    if not re.fullmatch(r"https://(www\.)?cityofranchocordova\.org" + DOCUMENT_PATH, url):
        return "not a /home/showpublisheddocument/{id}/{version} link"
    return ""


def permit_problem(old: str, new: str, has_questions: bool) -> str:
    if new not in PERMIT_VALUES:
        return f'"{new}" is not yes, no or depends'
    if old == "yes" and new == "no":
        # Telling someone they DON'T need a permit is the risky direction: always a human check.
        return "yes -> no always needs a manual review"
    if new == "depends" and not has_questions:
        return "a 'depends' project needs questions, written by hand first"
    return ""


def exempt_problem(text: str, permit_required: str, source_text: str) -> str:
    if permit_required == "yes":
        return "" if text == "" else "a 'yes' project has no exemption"
    if not text:
        return "empty"
    if len(text) >= MAX_EXEMPT_LENGTH:
        return f"{len(text)} characters (limit {MAX_EXEMPT_LENGTH - 1})"
    missing = numbers_in(text) - numbers_in(source_text)
    if missing:
        return f"numbers not in the chart text: {', '.join(sorted(missing))}"
    return ""


# ---------------------------------------------------------------- permit chart


def combined_answer(values: list[ChartValue]) -> str:
    """One answer for a project that uses one or two chart rows (roof: RE-ROOF + ROOF REPAIRS)."""
    answers = {value.permit_required for value in values}
    return answers.pop() if len(answers) == 1 else "depends"


def _friendly_condition(condition: str) -> str:
    """Chart shorthand -> plain words: "if under 7' high" -> "if under 7 feet high"."""
    text = re.sub(r"(\d)\s*'", r"\1 feet", condition)
    text = re.sub(r"\bSF\b", "square feet", text)
    if not re.match(r"(if|when|unless)\b", text, flags=re.IGNORECASE):
        text = f"if {text}"
    return text


def friendly_exempt_text(values: list[ChartValue]) -> str:
    """A plain-words exempt_when written from the chart (used only when the numbers changed)."""
    parts = []
    for value in values:
        if value.permit_required == "yes":
            answer = "permit needed"
        elif value.permit_required == "no":
            answer = "no permit needed"
        else:
            answer = f"no permit {_friendly_condition(value.condition)}"
        if len(values) > 1:
            parts.append(f"{value.label.capitalize()}: {answer}")
        else:
            parts.append(answer[0].upper() + answer[1:])
    return ". ".join(parts) + "."


def _chart_values(project: dict, rows: list[list[str]]) -> tuple[list[ChartValue], str]:
    """The chart rows for one project (chart_label, then chart_label_extra), or why not found."""
    values = []
    for key in ("chart_label", "chart_label_extra"):
        label = project.get(key)
        if not label:
            continue
        lookup = find_chart_row(rows, label)
        if lookup.value is None:
            return [], f'chart row "{label}": {lookup.problem}'
        values.append(lookup.value)
    if not values:
        return [], "no chart_label"
    return values, ""


def _new_exempt_when(project: dict, values: list[ChartValue], answer: str) -> tuple[str, str]:
    """(new exempt_when, note). Keeps the friendly text when the chart numbers are the same."""
    current = project.get("exempt_when", "")
    if answer == "yes":
        return "", ""
    conditions = " ".join(value.condition for value in values if value.condition)
    if not conditions:
        return current, ""  # plain "NO": nothing to compare, keep the hand-written text
    if current and numbers_in(conditions) == numbers_in(current):
        return current, ""
    note = "rewritten from the chart; review the wording"
    old_numbers = numbers_in(current) - numbers_in(conditions)
    for question in project.get("questions", []):
        stale = sorted(n for n in old_numbers if n in numbers_in(question.get("text", "")))
        if stale:
            note += f'; question "{question["id"]}" still says {", ".join(stale)}: update by hand'
    return friendly_exempt_text(values), note


def compare_project_chart(project: dict, rows: list[list[str]], source_url: str) -> Findings:
    findings = Findings()
    pid = project["id"]
    values, problem = _chart_values(project, rows)
    if not values:
        findings.not_found.append(f"{pid}: {problem} (kept {project.get('permit_required')!r})")
        return findings

    old_answer = project.get("permit_required", "")
    answer = combined_answer(values)
    chart_text = " ".join(value.cell for value in values)
    answer_blocked = ""
    if answer != old_answer:
        answer_blocked = permit_problem(old_answer, answer, bool(project.get("questions")))
        findings.changes.append(
            project_change(pid, "permit_required", old_answer, answer, source_url, answer_blocked)
        )
        findings.changes[-1].note = f'chart: "{chart_text}"'

    new_exempt, note = _new_exempt_when(project, values, answer)
    if new_exempt != project.get("exempt_when", ""):
        blocked = exempt_problem(new_exempt, answer, chart_text)
        if answer_blocked:
            blocked = "blocked together with permit_required"
        findings.changes.append(
            project_change(
                pid, "exempt_when", project.get("exempt_when", ""), new_exempt, source_url, blocked
            )
        )
        findings.changes[-1].note = note
    return findings


def compare_chart(permits: dict, rows: list[list[str]], source_url: str) -> Findings:
    """Every project against the chart, plus chart rows no project uses ("New on City site")."""
    findings = Findings()
    known_labels = []
    for project in permits.get("projects", []):
        findings.add(compare_project_chart(project, rows, source_url))
        known_labels += [project[k] for k in ("chart_label", "chart_label_extra") if project.get(k)]
    if not rows:
        findings.not_found.append("permit chart: no table rows could be read")
        return findings
    findings.new_on_site = unmatched_chart_labels(rows, known_labels)
    return findings


# ---------------------------------------------------------------- Forms page


def resolve_form_url(form: dict, links: list[FormLink]) -> tuple[str | None, str]:
    """(URL to store, note) for one form, or (None, why not found).

    First by City document id (same document, maybe a newer version), then by the form's name.
    """
    found = document_id(form.get("url", ""))
    if found:
        same_document = links_with_document_id(links, found[0])
        if form["url"] in same_document:
            return form["url"], ""
        if len(same_document) == 1:
            return same_document[0], "document updated (new version)"
        if len(same_document) > 1:
            return None, "has several versions on the page"
    by_name = links_named(links, form.get("name", ""))
    if len(by_name) == 1:
        return by_name[0], "new document link"
    if len(by_name) > 1:
        return None, f"appears {len(by_name)} times with different links"
    return None, "not on the Forms page"


def compare_project_forms(project: dict, links: list[FormLink], source_url: str) -> Findings:
    findings = Findings()
    pid = project["id"]
    old_forms = project.get("forms", [])
    new_forms, notes = [], []
    for form in old_forms:
        url, detail = resolve_form_url(form, links)
        if url is None:
            findings.not_found.append(f'{pid}: form "{form.get("name")}" {detail} (kept)')
            new_forms.append(dict(form))
            continue
        if url != form["url"]:
            notes.append(f'"{form["name"]}" {detail}: {form["url"]} -> {url}')
        new_forms.append({**form, "url": url})  # same keys, same order

    label = project.get("forms_label")
    if label and not any(normalize_label(f["name"]) == normalize_label(label) for f in new_forms):
        urls = links_named(links, label)
        if len(urls) == 1:
            new_forms.append({"name": label, "url": urls[0]})
            notes.append(f'added "{label}"')
        else:
            findings.not_found.append(f'{pid}: forms_label "{label}" found {len(urls)} times')

    if new_forms != old_forms:
        problems = [form_url_problem(f["url"]) for f in new_forms if form_url_problem(f["url"])]
        findings.changes.append(
            project_change(pid, "forms", old_forms, new_forms, source_url, "; ".join(problems))
        )
        findings.changes[-1].note = "; ".join(notes)
    return findings


def compare_forms(permits: dict, links: list[FormLink], source_url: str) -> Findings:
    findings = Findings()
    if not links:
        findings.not_found.append("forms page: no form links could be read")
        return findings
    for project in permits.get("projects", []):
        findings.add(compare_project_forms(project, links, source_url))
    return findings


# ---------------------------------------------------------------- Building and Safety page


def compare_apply_url(permits: dict, url: str | None, source_url: str) -> Findings:
    """The Rancho Cordova Online link in permits.json -> shared.apply_url."""
    findings = Findings()
    current = permits.get("shared", {}).get("apply_url", "")
    if url is None:
        findings.not_found.append('shared.apply_url: "Rancho Cordova Online" link not found (kept)')
    elif url != current:
        findings.changes.append(
            Change(
                file="permits.json",
                section="shared",
                entry_id="",
                field="apply_url",
                old=current,
                new=url,
                source_url=source_url,
                blocked=url_problem(url),
            )
        )
    return findings


# ---------------------------------------------------------------- Permit Services contact


def phone_problem(phone: str) -> str:
    return "" if re.fullmatch(r"\d{3}-\d{3}-\d{4}", phone) else f'"{phone}" is not 000-000-0000'


def email_problem(email: str) -> str:
    if email.lower().endswith("@cityofranchocordova.org"):
        return ""
    return f'"{email}" is not an @cityofranchocordova.org address'


def contact_change(key: str, field_name: str, old: str, new: str, source_url: str) -> Change:
    check = phone_problem if field_name == "phone" else email_problem
    return Change(
        file="city_contacts.json",
        section="contact",
        entry_id=key,
        field=field_name,
        old=old,
        new=new,
        source_url=source_url,
        blocked=check(new),
    )


def compare_contact(key: str, entry: dict, pages: list[tuple[str, str]]) -> Findings:
    """One contact against the pages, given as (url, text), in the order they are trusted."""
    findings = Findings()
    labels = CONTACT_LABELS[key]
    for url, text in pages:
        values = find_contact(text, labels)
        if values is None:
            continue
        if values.phone is None:
            findings.not_found.append(f"contacts.{key}.phone: no phone after the label (kept)")
        elif values.phone != entry.get("phone"):
            findings.changes.append(
                contact_change(key, "phone", entry.get("phone"), values.phone, url)
            )
        current_email = entry.get("email", "")
        if values.email is None:
            findings.not_found.append(f"contacts.{key}.email: no email after the label (kept)")
        elif (
            values.email.lower() != current_email.lower()
        ):  # same address, other capitals: no change
            findings.changes.append(contact_change(key, "email", current_email, values.email, url))
        return findings
    findings.not_found.append(f'contacts.{key}: label "{labels[0]}" not on the pages (kept)')
    return findings


def check_address(key: str, entry: dict, pages: list[tuple[str, str]]) -> Findings:
    """The street address is only CHECKED, never written: the file says it in a different form
    ("City Hall, 2729 Prospect Park Drive, Rancho Cordova, CA 95670") than the page does."""
    findings = Findings()
    place = ADDRESS_PLACES.get(key)
    if not place or "address" not in entry:
        return findings
    for url, text in pages:
        street = find_street_address(text, place)
        if street is None:
            continue
        if street.lower() not in entry["address"].lower():
            findings.notes.append(
                f'contacts.{key}.address: {url} says "{street}", the file says '
                f'"{entry["address"]}": check by hand'
            )
        return findings
    findings.not_found.append(f'contacts.{key}.address: "{place} is located at" not found (kept)')
    return findings


def compare_contacts(contacts: dict, pages: list[tuple[str, str]]) -> Findings:
    findings = Findings()
    for key in CONTACT_LABELS:
        entry = contacts.get("contacts", {}).get(key)
        if entry is None:
            continue
        findings.add(compare_contact(key, entry, pages))
        findings.add(check_address(key, entry, pages))
    return findings
