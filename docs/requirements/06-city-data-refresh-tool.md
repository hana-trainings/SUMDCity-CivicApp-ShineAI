# 06 - City Data Refresh Tool (permits first)

| | |
|---|---|
| **Status** | **Built** (CITY-701 to 704, 2026-11-28; CITY-705 waste refresh still optional). Usage, exit codes and the extra exit code 4 (uncommitted `data/city/` changes) in `scripts/README.md` |
| **Audience** | Trainer (builds and runs the tool); students reading it as an example |
| **Related docs** | [04 City Features](04-city-features.md) · [05 SMUD Data Refresh Tool](05-smud-data-refresh-tool.md) (same ideas) · [03 Non-functional](03-non-functional-requirements.md) · [`data/README.md`](../../data/README.md) |
| **Research** | 2026-11-27: cityofranchocordova.org answered **HTTP 403 "Access Denied"** (CDN bot protection) to every automated request, including `robots.txt` |

---

## 1. Why we need it

RanchoPermit answers only from `data/city/permits.json`. Permit rules, form names and links on the City website change, so
the trainer needs one command that **refreshes the data whenever it is run**, the same idea as the SMUD tool (doc 05).

## 2. The website blocks automated tools: what the tool does about it

The City site rejects scripts. The tool **must respect that**:

- It makes **one polite request per page** with an honest User-Agent (`RanchoCivicApp-Educational-Demo/1.0`).
  If the answer is 403, 429 or a bot-check page, it **stops trying that page**.
- It **never** works around the block: no fake browser User-Agent, no headless browser, no proxies, no cookies copied
  from a browser, no CAPTCHA services, no retries in a loop.
- Instead it uses **saved copies**: the trainer opens each page in a normal browser and saves it into
  `scripts/city_sources/permits/` using the file names in §4. Web pages are saved as **PDF with Print → Save as PDF**
  (the City's HTML pages don't save cleanly; tried 2026-11-27); an `.html` copy is used only if no `.pdf` exists.
  PDF documents are just downloaded.
  The tool prints exactly which pages to save and where.
- Saved copies are git-ignored (they are City documents; we keep only the facts we extract).
- If the City later publishes a feed, allows automated access or the tool learns `robots.txt` allows it, the live path
  already exists and is used first.

## 3. Usage

Run from the repo root with the virtual environment on:

```powershell
python scripts/refresh_city_data.py                 # refresh: fetch or read saved pages, validate, WRITE changes, print report
python scripts/refresh_city_data.py --preview       # same, but write nothing
python scripts/refresh_city_data.py --saved-only    # skip live requests, read only scripts/city_sources/
python scripts/refresh_city_data.py --only permits  # permits | contacts | links  (waste: CITY-705, later)
```

**Running the tool refreshes the data.** Safety comes from validation (§6), git (the run refuses if `data/city/` has
uncommitted changes, so every refresh can be reviewed with `git diff` and undone with `git restore`) and the report.

## 4. Sources and what may change

| Source page | Saved file name | Fields it may update in `permits.json` |
|---|---|---|
| "Do I Need a Permit?" chart (PDF), Building and Safety | `do-i-need-a-permit.pdf` | Per project: `permit_required` (`yes`/`no`/`depends`), `exempt_when` |
| Forms and Resources page | `forms-and-resources.pdf` | Per project: `forms` (name + URL), `permit_type` |
| Building and Safety page | `building-and-safety.pdf` | Shared: Rancho Cordova Online link, how-to-apply text |
| Permit Services contact (Building and Safety / Contact Us) | `contact-us.pdf` | `city_contacts.json` → `permit_services` phone, email, address (by label) |
| Link check: every URL in `data/city/*.json` | — | Nothing changes; broken links are reported |

The source URLs are stored in `data/city/permits.json` → `sources` (not in Python).

**Never changed by the tool:** hand-written fields (`summary`, `aliases`, `questions`, `notes`, `documents`), the list of
projects, 911 and safety text, any key the tool does not know. A project on the City page that is not in the file is
**reported** ("New on City site: …") for the trainer or a student story to add; the tool never creates projects.

## 5. Behavior

| # | Requirement |
|---|---|
| B1 | **Default run writes** validated changes. `--preview` writes nothing |
| B2 | For each source: try live (one request, 20 s timeout) unless `--saved-only`; on block or error use the saved file; if neither exists, list it under "Save this page" with its URL and target file name and leave its fields unchanged |
| B3 | **Report** printed and saved to `scripts/output/city-refresh-YYYYMMDD.md` (git-ignored): source used per page (live / saved, with the saved file's date), each changed field old → new with source URL, blocked changes and why, not-found values, new projects on the City site, broken links, final line "N changed, M blocked, K pages to save" |
| B4 | **Label-anchored parsing:** each value is read next to its project name or label (e.g. the chart row "Water heater"), never by position. Project names are matched through each project's `chart_label` / `forms_label` in the JSON |
| B5 | **Merge, don't replace:** update only the §4 fields; keep key order; never delete keys. A value not found stays as it is |
| B6 | Refuses to write if `data/city/` has uncommitted changes (git is the backup) |
| B7 | Atomic writes (temp file then replace), UTF-8, 2-space indent, final newline |
| B8 | After writing: set `verified_on` on each changed project and `last_updated` on the file, add rows to the `city/` change log in `data/README.md`, run the unit tests and print the result |
| B9 | Saved files older than 120 days are flagged "Re-save this page" in the report |
| B10 | Exit codes: 0 = done (changes written or none needed); 1 = preview found changes; 2 = validation blocked a change; 3 = pages to save and no saved copy |

## 6. Validation (blocked values are reported, never written)

| Data | Rule |
|---|---|
| `permit_required` | Must be `yes`, `no` or `depends`. A change from `yes` to `no` is **always blocked** for manual review (telling someone they don't need a permit is the risky direction) |
| `exempt_when` | Non-empty text under 200 characters; numbers (sq ft, %, feet) must appear in the source text |
| Form and page URLs | `https://` on `cityofranchocordova.org` (or `codepublishing.com/CA/RanchoCordova` for municipal code); stored exactly as published (`/home/showpublisheddocument/{id}/{version}`). A new version number for the same `{id}` is reported as "document updated". Lookalike sites are rejected (e.g. `cityofrc.us` is Rancho **Cucamonga**, `cordovarpd.gov` is the park district) |
| Phones and emails | Phone matches `\(?\d{3}\)?[-. ]\d{3}-\d{4}`; email ends with `@cityofranchocordova.org`; found by its label |
| Whole file | Still loads with `seed_data.load_json`, passes the `permits.json` schema test, and `python -m pytest tests/unit -q` passes |

## 7. Code structure

| File | Purpose |
|---|---|
| `scripts/refresh_city_data.py` | Command-line entry (arguments, printing, exit code) |
| `scripts/city_refresh/fetch.py` | Polite single live request or saved file; detects blocks |
| `scripts/city_refresh/parse_permits.py` | Pure functions: chart PDF table (`pdfplumber` `extract_tables()` reads the two-column chart cleanly, tested 2026-11-27) and forms page text (PDF print, or HTML via `beautifulsoup4`) → values |
| `scripts/city_refresh/parse_contacts.py` | Contact page → Permit Services phone, email, address |
| `scripts/city_refresh/compare.py` | Current JSON + parsed values → changes; validation |
| `scripts/city_refresh/write.py` | Merge, atomic write, `verified_on`, change log |
| `scripts/city_refresh/links.py` | Link check for every URL in `data/city/` (HEAD then GET, 1 s apart; 403 from a bot block is reported as "blocked, check by hand", not "broken") |
| `tests/fixtures/city_pages/` | **Small hand-made** sample HTML and text that mimic the City pages' structure (no copies of City documents) |
| `tests/unit/test_city_refresh_*.py` | Offline tests |

No Streamlit and no LLM in the tool. If SMUD-701 is built first, share small helpers (atomic write, change log) instead of copying them.

## 8. Stories and acceptance criteria

#### CITY-701 Fetch with saved-page fallback (3 pts)
- AC1 One live request per page with the §2 User-Agent; 403/429/bot-check → "blocked", no retry loop, no workaround.
- AC2 `--saved-only` makes no network request (test with networking disabled).
- AC3 A missing saved file is listed under "Save this page" with URL and file name; the run continues with the other sources.

#### CITY-702 Parse the permit chart and forms page (5 pts)
- AC1 From the fixture chart text, returns `permit_required` and `exempt_when` for each base project by its `chart_label` (e.g. Patio cover → `depends`, "under 120 sq ft"; Water heater → `yes`).
- AC2 From the fixture forms page, returns form name + URL per project by `forms_label`; works from the PDF print (link text followed by the URL in brackets) and from HTML.
- AC3 A row that is missing or reads ambiguously returns "not found" (never a guess).

#### CITY-703 Compare, validate, write and report (5 pts)
- AC1 Default run writes only changed §4 fields, keeps all other keys and order, sets `verified_on`, appends to the change log.
- AC2 `--preview` leaves every file byte-for-byte unchanged (test).
- AC3 `yes` → `no` change is blocked (exit 2) and listed; a lookalike-domain URL is blocked.
- AC4 Refuses to run with uncommitted changes in `data/city/`.
- AC5 Report saved to `scripts/output/` with the B3 sections.

#### CITY-704 Contacts and link check (3 pts)
- AC1 Permit Services phone and email refreshed by label; a missing label leaves the old value and reports "not found".
- AC2 Every URL in `data/city/*.json` checked; broken links reported, bot-blocked links reported separately; nothing changed because of a link.

#### CITY-705 Waste guide refresh (later, optional) (5 pts)
- AC1 Reads the Atlas Disposal residential guide (live is allowed by its `robots.txt`; wait 10 s between requests) or a saved copy.
- AC2 Refreshes bin "yes"/"no" example lists and curbside program text; never changes item `bin` values automatically (reported for review).
- AC3 Same report, validation and git rules as permits.

## 9. Out of scope

A button in the app; scheduled runs; any LLM; scraping grants (hand-maintained once a year, story CITY-006); creating projects;
any attempt to get around the City site's protection.

## 10. Open questions

| # | Question | Default |
|---|---|---|
| R4 | Ask the City (Building and Safety) for permission or a data file? | Trainer may ask; the tool works without it |
| R5 | Keep saved City pages out of git? | Yes (git-ignored); only extracted facts are committed |
