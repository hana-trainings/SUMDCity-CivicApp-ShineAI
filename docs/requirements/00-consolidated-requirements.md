# 00 - Consolidated Requirements

**Project:** SMUD + City Civic App (repo `SUMDCity-CivicApp-ShineAI`)
**Purpose:** Educational demo that brings SMUD energy tools and City services together in one Streamlit app. It is the final project for the AI cohort: the trainer builds the base app, then students add features from extra stories.
**Stack:** Streamlit + Python 3.12 · OpenAI (chat turns, vision, moderation) · JSON seed files (no database)
**Guiding rule:** Keep the architecture simple. Students have 12 to 14 weeks of AI and programming experience.

> **Source of truth for SMUD features:** [source/smud-streamlit-rebuild-requirements.md](source/smud-streamlit-rebuild-requirements.md) (v1.1, 2026-11-27).
> The documents below restate it as stories and add the shared UI/UX and non-functional rules.
> If a document here disagrees with the source on SMUD **behavior**, the source wins. Section 7 below lists the
> intentional **structural** differences (folder layout, entry point).

| Document | Contents |
|---|---|
| [01 - SMUD Features & User Stories](01-smud-features-user-stories.md) | Shared foundation stories (CORE) and SMUD stories with acceptance criteria |
| [02 - UI / UX Requirements](02-ui-ux-requirements.md) | **Common to all features (SMUD and City):** visual design, design tokens, components, chat design, screens, accessibility |
| [03 - Non-Functional Requirements](03-non-functional-requirements.md) | Secrets, safety, privacy, LLM rules, performance, testing, deployment |
| [04 - Rancho Cordova City Features](04-city-features.md) | City features RanchoFix, RanchoGreen, RanchoPermit, RanchoGrant: behavior, data, trainer stories |
| [05 - SMUD Data Refresh Tool](05-smud-data-refresh-tool.md) | **Planned (SMUD-701).** Trainer tool that refreshes `data/smud/` from smud.org when run: validation, change log, `--preview` |
| [06 - City Data Refresh Tool](06-city-data-refresh-tool.md) | **Planned (CITY-701 to 705).** Trainer tool that refreshes `data/city/permits.json` when run; uses browser-saved pages because the City site blocks automated tools |
| [Work planner](../planning/rancho-work-planner.md) · [Student stories](../planning/rancho-student-stories.md) | Who builds what, phases, tracking board · student stories with acceptance criteria and AI prompts |
| [source/](source/smud-streamlit-rebuild-requirements.md) | Original SMUD specification, copied unchanged |

---

## 1. Goals

1. Give students a realistic, end-to-end AI app to extend: chat UX, LLM extraction, rule-based safety, config-driven data, tests.
2. Match the SMUD Assistant demo's features **one-for-one** (source §1, §2). Do not invent new SMUD modules.
3. **Chat-first** for every SMUD module. Report Issue must never become a long form (source §6.3.0).
4. Look **professional and modern** across all features, well beyond Streamlit's default look (doc 02).
5. Safety first: emergencies never create a normal case (source §6.3.1).
6. City features (doc 04) reuse the same shell, components, style and safety habits, and add photo AI.

## 2. Users

| Persona | Who | Main needs |
|---|---|---|
| **SMUD customer** | Sacramento-area resident or small business | Understand their bill, report a streetlight or theft safely, find rebates, save on peak hours |
| **City resident** | Rancho Cordova resident (doc 04 §2) | Report street problems, sort waste correctly, understand permits |
| **Community organization** | Local nonprofit, school group or club (doc 04 §2) | Find City funding, check preliminary eligibility, prepare an application |
| **Trainer** | Builds the base app, writes the student stories | Clean layers, clear contracts, easy demo |
| **Student developer** | Cohort member building extra stories | Simple patterns to copy, tests that run offline, clear rules |

There are **no user accounts** (source §1, §13).

## 3. Feature summary

| # | Feature | Area | Stories (doc 01) | Source section |
|---|---|---|---|---|
| 0 | App shell, settings, seed data, territory, LLM wrapper, chat kit, style system | Shared | CORE-01 to CORE-07 | §3 to §5, §7, §8 |
| 1 | Home / hub | Shared + SMUD | SMUD-101 | §6.1 |
| 2 | Bill Comparison (chat + optional PDF upload) | SMUD | SMUD-201 to SMUD-203 | §6.2 |
| 3 | Report Issue (streetlight, power theft, safety gate) | SMUD | SMUD-301 to SMUD-306 | §6.3 |
| 4 | Incentive Finder (catalog + live smud.org) | SMUD | SMUD-401, SMUD-402 | §6.4 |
| 5 | Incentive Finder: live search only | SMUD | SMUD-501 | §6.5 |
| 6 | Equipment Advisor (time-of-use savings) | SMUD | SMUD-601 | §6.6 |
| 7a | Shared City pieces (photo input, vision, moderation, City area, demo cases, seed data) | City | CITY-001 to 007 (trainer) | Doc 04 §3 |
| 7b | RanchoFix: report a street problem | City | CITY-101 to 106 (trainer), CITY-121 to 125 (students) | Doc 04 §4 |
| 7c | RanchoGreen: recycling helper | City | CITY-201 to 204 (trainer), CITY-221 to 225 (students) | Doc 04 §5 |
| 7d | RanchoPermit: permit helper | City | CITY-301 to 310, 321 to 324 (students) | Doc 04 §6 |
| 7e | RanchoGrant: grant navigator | City | CITY-401 to 410 (students) | Doc 04 §7 |
| 7f | City data refresh tool (permits) | City data | CITY-701 to 705 (trainer) | Doc 06 |
| 8 | Data refresh tool (trainer command line, not in the app) | SMUD data | SMUD-701 (planned) | §8.2, doc 05 |

## 4. UI/UX summary (doc 02)

- **One look for the whole app.** SMUD and City pages share the same theme, components and chat patterns.
- **Style:** clean, calm, civic and modern. Navy and blue base, white cards, generous spacing, the Atkinson Hyperlegible font (designed for readability), Material Symbols icons, no emoji icons, no gradients.
- **How we beat the default Streamlit look:** a full theme in `.streamlit/config.toml`, plus one small stylesheet in `app/components/style.py` that styles **only keyed containers** (`.st-key-*`). Pages never write CSS.
- **Chat-first:** one question at a time, quick-reply chips, a friendly confirm card, a case receipt, and a red emergency panel that replaces the chat.
- WCAG 2.1 AA, mobile-friendly at 390px, never color alone.

## 5. Non-functional summary (doc 03)

- **Secrets:** `OPENAI_API_KEY` only from `.env` or `st.secrets`; never logged or committed. If it is missing, show a clear setup message.
- **Safety:** emergency keywords and types short-circuit to safety content; no case file; 911 first.
- **Privacy:** benchmarks only when the group has 50 or more homes; no neighbor data; case files are git-ignored and local only.
- **LLM:** structured JSON turns; **server-side validation always wins**; no made-up rebate amounts.
- **Data:** every rate, rebate, benchmark and contact comes from JSON seed files, never hard-coded.
- **Tests:** pytest runs offline (OpenAI and smud.org are mocked) and covers the areas in source §12.

## 6. Data overview

No database is needed for SMUD features. All lookup data is JSON in `data/smud/`, copied from the reference repo
`C:\Projects\SMUD - BillComparision\app\data\` (source §8). **[data/README.md](../../data/README.md) is the inventory:**
each file, what uses it, and every change made to the copies.

| File (`data/smud/`) | Used by |
|---|---|
| `smud_territory.json` | Territory checks (Bill, Report Issue, Incentives; City can reuse) |
| `benchmarks.json` | Bill Comparison (incl. `housing_defaults`) |
| `tou_schedules.json` | Equipment Advisor |
| `rates.json` | Reference only |
| `incentives.json` | Incentive Finder |
| `emergency_contacts.json` | Safety gate, emergency panel |
| `issue_keywords.json` | Safety gate, report-type detection (new in this repo) |
| `dark_streetlight_schema.json` | Streetlight flow |
| `power_theft_schema.json` | Power theft flow |
| `issue_forms.json` | Case receipt (official URLs) |
| `metadata.json` | "Data last updated" caption |

City data lives in `data/city/` (doc 04 §3.2 and §8, story CITY-006): `city_area.json`, `city_contacts.json`, `fix_categories.json`, `fix_safety.json`, `waste_guide.json`, `permits.json`, `grants.json`. City demo requests are saved as `data/submitted_cases/city_<RCC-id>.json` (git-ignored). Runtime output: `data/submitted_cases/case_<case_id>.json` (git-ignored; only `.gitkeep` is committed).

**Data rules:** business and safety data (rates, ZIPs, phones, programs, emergency keywords) live in JSON;
language-parsing helpers (skip/confirm phrases, nicknames, date patterns) stay as constants in their service file.
Corrections made to the copies (Time-of-Day rates, housing defaults, townhouse) are listed in `data/README.md`.

## 7. Architecture and decisions

Layers stay the same as the repo skeleton: **page (`app/views`) -> service (`app/services`) -> seed JSON / OpenAI / smud.org**.
Pages hold no business rules. Services are pure Python and can be tested without Streamlit (source §5).

### 7.1 Mapping from the source's suggested layout

The source's layout (source §10) is a suggestion. This repo keeps its existing structure:

| Source suggests | This repo uses | Why |
|---|---|---|
| `Home.py` + `streamlit run Home.py` | `app/streamlit_app.py` + `streamlit run app/streamlit_app.py` | One entry point that registers every page with `st.navigation`, grouped into SMUD and City sections |
| `pages/1_Bill_Comparison.py` ... | `app/views/smud_bill_comparison.py` ... | A folder named `pages/` switches Streamlit to its old multipage mode (see `app/config/routes.py`) |
| `services/*.py` | `app/services/smud/*.py` (SMUD) and `app/services/*.py` (shared: `llm.py`, `territory.py`, `seed_data.py`) | City services get their own folder later; shared code is not duplicated |
| `models/` | `app/models/` (Pydantic) | Same |
| `data/` | `data/smud/` (and `data/city/` later) at the repo root | Keeps each area's data separate |

Source acceptance criteria that mention `streamlit run Home.py` are met by `streamlit run app/streamlit_app.py`.

### 7.2 Decisions

| # | Decision | Reason |
|---|---|---|
| D1 | **No Supabase and no sign-in for SMUD features.** Cases are local JSON files. | Source §1, §5, §13. Simplest architecture |
| D2 | The skeleton's settings check (`SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`) is replaced with `OPENAI_API_KEY` / `OPENAI_MODEL` / optional `CASES_DIR` (story CORE-02). The Supabase client file and the `supabase` package were removed; if City needs a database (Q2), restore `app/services/supabase_client.py` from the first commit. | The app must start without Supabase keys; no unused code for students to trip over |
| D3 | OpenAI is the LLM provider, model from `OPENAI_MODEL` (default `gpt-4o-mini`). | Source §3.2, §4.3 |
| D4 | `layout="centered"` for the whole app. | Chat-first pages read best at a fixed reading width; doc 02 §6 |
| D5 | New packages added to `requirements.txt`, pinned: `openai`, `pydantic`, `httpx`, `pdfplumber`, `beautifulsoup4`. | Source §4.1 |
| D6 | **No database and no sign-in for City features either.** City requests are local JSON files with demo reference numbers `RCC-YYYYMMDD-XXXXXX`, never sent to the City (answers Q2). | Simplest; same pattern as SMUD cases |
| D7 | Photo AI uses the same OpenAI key and model (`gpt-4o-mini` reads images); every photo and City message passes OpenAI moderation first; photos are stripped of metadata and never saved. `pillow` is pinned. | Teaches vision safely; training groups may include minors |
| D8 | The AI suggests, data decides: departments, bins, permit answers, eligibility and deadlines come from `data/city/`. | Same as SMUD NFR-LLM-02 |
| D9 | Running a refresh tool refreshes the data (validated writes; `--preview` to only look). The City tool never bypasses the City site's bot blocking and uses browser-saved pages instead. | Trainer request 2026-11-27; research found HTTP 403 for automated requests |

## 8. Scope

**In scope:** everything in section 3 (City rows 7a to 7f per the work planner; the refresh tools, rows 7f and 8, are built by the trainer), seed data, offline unit tests, local run and Streamlit Community Cloud.

**Out of scope (source §13):** Carbon Calculator; real SMUD OMS or form submission; user accounts; Green Button; weather API; neighbor-level data; FastAPI/Jinja UI; CCA bill comparison UI; production eligibility decisions. City: everything in doc 04 §10 (sending to City systems, saving photos, fees, approvals, grant decisions, bypassing website protection).

## 9. Open questions

| # | Question | Default if not answered |
|---|---|---|
| Q1 | Is "Rancho CITY" the **City of Rancho Cordova**? | **Answered: yes** |
| Q2 | Will City features need a database (Supabase) or sign-in? | **Answered: no** (decision D6) |
| Q3 | Which stories does the trainer build, and which go to students? | **Answered (City):** trainer builds shared City pieces, RanchoGreen, RanchoFix and the City refresh tool; students build RanchoPermit, RanchoGrant and the extensions. See `docs/planning/rancho-work-planner.md`. SMUD features are already built |
| Q4 | Brand name shown in the app? | "Civic App" for the shell, "SMUD Assistant" as the SMUD section's assistant name (source §6.1). No official SMUD or City logos (doc 03 NFR-BRAND-01) |
| Q5 | Is the folder name `SUMDCity` intentional (vs `SMUDCity`)? | Keep as is |

## 10. Suggested build order

1. CORE-01 to CORE-07: shell, settings, seed loader, territory, LLM wrapper, chat kit, style system.
2. SMUD-101 Home hub.
3. SMUD-302 safety gate, then SMUD-301 Report Issue chat shell, SMUD-303 streetlight, SMUD-305 submission, SMUD-304 power theft, SMUD-306 pole graffiti.
4. SMUD-201 to SMUD-203 Bill Comparison.
5. SMUD-601 Equipment Advisor.
6. SMUD-401, SMUD-402, SMUD-501 incentives.
7. City Phase 0: shared City pieces and seed data (CITY-001 to 007).
8. City Phase 1: RanchoGreen (CITY-201 to 204), then RanchoFix (CITY-101 to 106).
9. City Phase 2: permit data refresh tool (CITY-701 to 704, doc 06); then SMUD-701 (doc 05) reusing its helpers.
10. City Phase 3: student stories (RanchoPermit, RanchoGrant, extensions), see the work planner.

The safety gate comes before any issue intake so it can never be skipped.

## 11. Traceability

| Feature | Stories (doc 01) | Screens (doc 02 §8) | Key NFRs (doc 03) | Source acceptance (§12) |
|---|---|---|---|---|
| Shell and foundation | CORE-01 to 07 | S0, S8 | NFR-SEC-01 to 04, NFR-LLM-01, NFR-QUAL-01 to 04 | Engineering |
| Home | SMUD-101 | S1 | NFR-DATA-02 | — |
| Bill Comparison | SMUD-201 to 203 | S2 | NFR-PRIV-01, 02, NFR-DATA-01 | Bill Comparison |
| Report Issue | SMUD-301 to 306 | S3 | NFR-SAFE-01 to 04, NFR-PRIV-03, NFR-LLM-02 | Report Issue |
| Incentives | SMUD-401, 402, 501 | S4, S5 | NFR-EXT-01 to 03, NFR-LLM-03 | Incentives |
| Equipment Advisor | SMUD-601 | S6 | NFR-DATA-01 | Equipment |
| City shared pieces | CITY-001 to 007 | S0, S1, S7 | NFR-IMG, NFR-MOD, NFR-CITY-01, 02 | Doc 04 §3 |
| RanchoFix | CITY-101 to 106, 121 to 125 | S9 | NFR-CITY-02, 05, NFR-IMG-01 to 03 | Doc 04 §4 |
| RanchoGreen | CITY-201 to 204, 221 to 225 | S10 | NFR-CITY-01, 04, NFR-MOD-02 | Doc 04 §5 |
| RanchoPermit | CITY-301 to 310, 321 to 324 | S11 | NFR-CITY-03, 04, NFR-LLM-03 | Doc 04 §6 |
| RanchoGrant | CITY-401 to 410 | S12 | NFR-CITY-03, 04, NFR-LLM-03 | Doc 04 §7 |
| City data refresh tool | CITY-701 to 705 (doc 06) | — (command line) | NFR-DATA-05, 06 | Doc 06 |
| Data refresh tool | SMUD-701 (doc 05) | — (command line) | NFR-DATA-01, 04, 05, NFR-EXT-01 | §8.2 |
