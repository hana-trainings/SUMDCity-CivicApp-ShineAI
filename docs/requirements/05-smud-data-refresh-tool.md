# 05 - SMUD Data Refresh Tool (planned)

| | |
|---|---|
| **Status** | **Planned, not built.** Story **SMUD-701**, built by the trainer (see `docs/planning/rancho-work-planner.md`). Until it exists, data is updated by hand (see `data/README.md` → "Updating data") |
| **Audience** | Trainer (runs the tool); the developer or student who builds it |
| **Related docs** | [00 Consolidated](00-consolidated-requirements.md) · [01 SMUD Stories](01-smud-features-user-stories.md) · [03 Non-functional](03-non-functional-requirements.md) · [`data/README.md`](../../data/README.md) |
| **Source** | Source spec §8.2 ("Seed refresh (optional tooling)"); review of the previous cohort's scraper on 2026-11-27 |

---

## 1. Why we need it

All SMUD lookup data lives in `data/smud/*.json` (rates, rebates, phone numbers, links). It was
scraped from smud.org on 2026-07-05 and goes stale: rates change every season, rebate amounts
change, links move. The trainer needs a safe, repeatable way to check smud.org and update the files.

### 1.1 Why we don't reuse the previous cohort's scraper

`SMUD - BillComparision/app/scraper/smud_scraper.py` exists but must not be copied as is:

| Problem | Effect |
|---|---|
| Its peak-rate pattern `Peak:\s*\$` also matches inside "Off-**Peak:**", which comes first on the page | Saved the off-peak price as the peak price, so every Equipment Advisor saving was $0 (tested 2026-11-27) |
| It does not build `incentives.json`; it only patches amounts on the 14 hand-written programs | New or retired programs are never noticed |
| It replaces every program's specific `official_url` with the generic rebates page | Customers lose the direct link |
| It overwrites files with no preview, no checks and no backup | Would silently undo this repo's fixes (corrected rates, power theft form link, EV advisor contacts) |
| It maps the after-hours streetlight number to the outage phone | Wrong phone could be shown in an emergency |

## 2. Goals and non-goals

**Goals**
1. One command that fetches the relevant smud.org pages and **refreshes the data whenever it is run** (decision 2026-11-27, same as the City tool in doc 06).
2. Every change is reviewable: the run refuses to start with uncommitted changes in `data/`, prints a report, and can be undone with `git restore`. `--preview` shows changes without writing.
3. Bad data is blocked by validation rules (§6), especially for safety phone numbers and rates.
4. Every change is traceable: date, source page, old value, new value.
5. Simple enough for a student to read and extend.

**Non-goals**
- **No button in the app.** Refreshing is a trainer task, never something an app visitor can trigger (scraping can break; unchecked safety or money data must not go live).
- No automatic or scheduled runs.
- No inventing program details: new rebates found on smud.org are **reported**, and the trainer adds them by hand.
- No LLM in the tool (deterministic parsing only).
- No changes to data that smud.org does not publish (see §4.2).

## 3. User and usage

The trainer runs it locally from the repo root with the virtual environment on:

```powershell
python scripts/refresh_smud_data.py              # refresh: fetch, compare, validate, WRITE changes, print report
python scripts/refresh_smud_data.py --preview    # same, but write nothing
python scripts/refresh_smud_data.py --only rates # limit to one source: rates | rebates | contacts | links
python scripts/refresh_smud_data.py --offline tests/fixtures/smud_pages  # use saved pages (for tests/demos)
```

Typical rhythm: before each cohort or demo, and after SMUD announces new seasonal rates (June 1, October 1).

## 4. What it reads and what it may change

### 4.1 Sources and target fields

| Source page (from `metadata.json` → `urls`) | Fields it may update |
|---|---|
| Residential Time-of-Day rate details (`https://www.smud.org/Rate-Information/Residential-rates/Time-of-Day-5-8pm-Rate/Rate-details`) and residential rates page | `tou_schedules.json` → `rates.*`, `seasons.*`, `peak_hours.description`; `rates.json` → `scraped.*`; `benchmarks.json` → `smud_service_area.avg_bill`, `utility_comparison_750_kwh` |
| Rebates for my home (`urls.rebates_home`) | `incentives.json` → `incentive_min` / `incentive_max` of **existing** programs only; report rebates on the page that match no program |
| Report a dark streetlight (`urls.streetlight`) | `emergency_contacts.json` → `streetlight_hazardous_phone_business`, `streetlight_hazardous_phone_after_hours`; `issue_forms.json` → `forms.streetlight_out.hazardous_note` |
| Outages (`urls.outages`) | `emergency_contacts.json` → `smud_outage_phone`, `smud_emergency_phone` (each matched by its own label, never by position) |
| Link check (every URL in `incentives.json`, `issue_forms.json`, `emergency_contacts.json`, `metadata.json`, `smud_territory.json`) | Nothing is changed; broken links (non-200 after redirects) are reported |

### 4.2 Never changed by the tool

`smud_territory.json`, `dark_streetlight_schema.json`, `power_theft_schema.json`,
`issue_keywords.json`, `benchmarks.json` → `zip_averages` / `similar_homes` / `housing_defaults`
(not published by SMUD), safety instruction text, the list of programs and their text fields
(eligibility, steps, documents), and any key the tool does not recognize.

## 5. Behavior

| # | Requirement |
|---|---|
| B1 | **Running the tool refreshes the data**: validated changes are written. `--preview` writes nothing and exits after the report |
| B2 | **Report** (plain text, also saved to `scripts/output/refresh-report-YYYYMMDD.md`, git-ignored): per file, each changed field with old value → new value and the source URL; validation failures; programs found on smud.org that are not in the catalog; broken links; a final line "N changes, M blocked" |
| B3 | **Parsing is label-anchored**: every value is read next to its exact label (e.g. "Peak" must not be preceded by "Off-" or "Mid-"; use word boundaries). Seasons (summer Jun 1–Sep 30 / non-summer) are detected from page headings |
| B4 | **Merge, don't replace**: update only the fields in §4.1, keep every other key and its order, never delete a key |
| B5 | A value that cannot be found is **left unchanged** and listed as "not found" (never written as null) |
| B6 | A writing run refuses to start if `data/` has uncommitted git changes (git is the backup); the trainer commits or stashes first, then reviews the refresh with `git diff` |
| B7 | Writes are atomic (write a temp file, then replace) with UTF-8, 2-space indent and a final newline |
| B8 | After writing: set `last_updated` / `last_refreshed` on each changed file, update `metadata.json` (`last_refreshed`, `files_updated`) and append one row per changed file to the change table in `data/README.md` |
| B9 | Polite fetching: User-Agent `SMUD-Assistant-Educational-Demo/2.0`, 20 s timeout, one request per page, no crawling, no retries beyond one |
| B10 | Exit codes: 0 = no changes or written cleanly; 1 = changes found in preview; 2 = validation blocked a change; 3 = a page could not be fetched |

## 6. Validation rules (a failing value is blocked and reported, never written)

| Data | Rule |
|---|---|
| Time-of-Day rates | Every rate between $0.05 and $1.00 per kWh; summer: peak > mid-peak > off-peak; non-summer: peak > off-peak |
| Peak hours | Description still mentions 5 PM and 8 PM (the app's 3-hour window); otherwise block and ask the trainer to review the Equipment Advisor |
| Fixed charge / average bill | Positive and within ±50% of the current value |
| Rebate amounts | Whole dollars, `incentive_min ≤ incentive_max`, within ±75% of the current value (bigger jumps are blocked for manual review) |
| Phone numbers | Match `1-\d{3}-\d{3}-\d{4}`; each phone is found by its own label; 911 is never changed |
| URLs | `https://` on `smud.org` or a subdomain only |
| Files | Every changed file must still load with `app/services/seed_data.load_json` and the unit tests must pass (`python -m pytest tests/unit -q`) before the tool reports success |

## 7. Code structure (keep it simple)

| File | Purpose |
|---|---|
| `scripts/refresh_smud_data.py` | Thin command-line entry (argument parsing, printing) |
| `scripts/smud_refresh/fetch.py` | Fetch pages (or read saved ones with `--offline`) |
| `scripts/smud_refresh/parse.py` | Pure functions: page HTML → values (one function per source) |
| `scripts/smud_refresh/compare.py` | Current JSON + parsed values → list of changes; validation |
| `scripts/smud_refresh/write.py` | Merge and write, metadata and change-log updates |
| `tests/fixtures/smud_pages/*.html` | Saved copies of each smud.org page used by the tests |
| `tests/unit/test_smud_refresh_*.py` | Offline tests |

The tool must not import Streamlit. It may import `app/services/seed_data.py` and `app/services/territory.py`.

## 8. Acceptance criteria (SMUD-701)

- [ ] `--preview` prints the report and leaves every file byte-for-byte unchanged
- [ ] **Regression:** on a page containing "Off-Peak: $0.1550 … Mid-Peak: $0.2139 … Peak: $0.3765", the parser returns peak 0.3765, mid-peak 0.2139, off-peak 0.1550
- [ ] A changed summer peak rate on the saved page appears in the report with old → new value and source URL; a normal run writes only that field and keeps all other keys
- [ ] A rate set where peak ≤ off-peak is blocked (exit 2) and not written
- [ ] A phone that is missing from the page is reported "not found" and the old value stays
- [ ] A rebate on the page with no matching program is listed under "Not in catalog"; no program is created
- [ ] Program `official_url` values are never replaced by the generic rebates page
- [ ] A broken link is reported; nothing is changed because of it
- [ ] A writing run with uncommitted changes in `data/` refuses to start
- [ ] After a writing run: `metadata.json` and `data/README.md` change log are updated, and `python -m pytest tests/unit -q` passes
- [ ] All tool tests run offline from `tests/fixtures/smud_pages/`

## 9. Out of scope

A web UI for the tool; scheduled runs; scraping ZIP-level benchmarks; automatic creation of new
programs; translating pages; City (Rancho Cordova) data (see doc 06).

## 10. Open questions

| # | Question | Default if not answered |
|---|---|---|
| R1 | Should the rates source also update the non-summer season automatically? | Yes, with the same validation |
| R2 | Should the tool also refresh safety instruction text from smud.org? | No; safety wording stays hand-reviewed |
| R3 | Who builds SMUD-701: trainer or a student team? | Trainer (work planner Phase 2, with the City tool) |
