# SMUD Assistant — Streamlit Rebuild Requirements

**Purpose:** Complete build specification for an AI coding agent (or student cohort) to recreate the **same educational features** as the existing SMUD Assistant demo, using **Streamlit** instead of FastAPI + Jinja chat UI.

**Do not invent new product modules.** Match feature parity with the reference app (v2.0 educational demo). Carbon Calculator (legacy Module 5) is **out of scope** unless explicitly re-added later.

| Field | Value |
|-------|-------|
| Document version | 1.1 |
| Date | 2026-11-27 |
| Audience | AI builder in a **separate repo** |
| Reference product | SMUD Assistant chat demo (FastAPI) |
| Target stack | **Streamlit** + Python 3.11+ |
| Build instruction | Implement from this document + copied seed JSON; do not require the old web UI |
| UX mandate | **Chat-first** for all modules, especially Report Issue — not multi-field forms |

---

## How to use this document (for the AI builder)

1. Treat this file as the **single source of truth** for scope, behavior, seed data, and acceptance tests.
2. Copy all seed files listed in [§8 Seed data](#8-seed-data-required) into the new repo under `data/` (or `app/data/`).
3. Implement a **multipage Streamlit app** with one page per module (or a sidebar module switcher).
4. Prefer a thin UI layer (`streamlit`) over domain logic in `services/` packages so logic can be unit-tested without Streamlit.
5. Do **not** call production SMUD OMS/CS APIs. Persist demo cases locally as JSON.
6. Every user-facing estimate must include a clear **educational / estimate disclaimer**.

---

## 1. Product summary

Educational demo for Sacramento Municipal Utility District (SMUD) that helps customers:

| Module | Streamlit page suggestion | What it does |
|--------|---------------------------|--------------|
| **Home / Hub** | `Home.py` or landing | Navigate to modules; short product intro |
| **Bill Comparison** | `pages/1_Bill_Comparison.py` | Compare bill $ and kWh vs ZIP / similar-home / service-area benchmarks; optional PDF upload |
| **Report Issue** | `pages/2_Report_Issue.py` | **Friendly chat intake** (not a complex form): ask one question at a time, collect answers, confirm, submit; emergency short-circuit |
| **Incentive Finder** | `pages/3_Incentive_Finder.py` | Match local program catalog + optional live smud.org search |
| **Incentive Finder — Live** | `pages/4_Incentive_Live.py` | Live smud.org search with plain-English LLM explanation |
| **Equipment Advisor** | `pages/5_Equipment_Advisor.py` | TOU peak vs off-peak savings advice for household appliances |

**Explicitly not in this rebuild:** Carbon Calculator; auth; Green Button meter auth; real OMS submission; CCA component bill compare UI; production eligibility decisions.

---

## 2. Goals and non-goals

### Goals

- Same customer-facing capabilities as the reference demo.
- **Chat-first UX (mandatory):** customers talk naturally; the assistant asks questions and collects answers in a friendly guided conversation. They must **not** be forced to fill a long multi-field bureaucratic form.
- Config-driven rates, benchmarks, incentives, territory, emergency copy (JSON seed files).
- Safety-first issue reporting (emergencies never create a normal case).
- SMUD territory checks where address/ZIP is required.
- OpenAI for natural-language turns where the reference app uses an LLM.
- Unit tests that encode the behaviors in [§12 Acceptance criteria](#12-acceptance-criteria).

### Non-goals

- Pixel-perfect clone of the FastAPI/Jinja UI.
- Hard-coding rate or rebate amounts in Python (load from JSON).
- Claiming power is safe/restored without an authorized system.
- Exposing identifiable neighbor data (benchmarks are aggregated; cohort ≥ 50).
- Replacing SMUD’s official rebate/OMS systems.
- **Exposing SMUD’s official web form field-for-field as a giant Streamlit form** (schemas are for *backend validation*, not for dumping every enum on one page).

---

## 3. Prerequisites

### 3.1 People / environment

| Requirement | Details |
|-------------|---------|
| Python | **3.11 or 3.12 recommended** (minimum 3.10) |
| pip / venv | Standard virtual environment |
| Git | Clone / commit |
| OpenAI account | API key for chat modules |
| Internet | OpenAI + optional live smud.org search + Streamlit CDN assets |
| OS | Windows, macOS, or Linux |

### 3.2 Accounts and secrets

Create `.env` (never commit):

```env
OPENAI_API_KEY=sk-your-actual-key-here
OPENAI_MODEL=gpt-4o-mini
```

Optional:

```env
# If deploying somewhere ephemeral
CASES_DIR=/tmp/smud_submitted_cases
```

### 3.3 Runtime commands (target)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run Home.py
# default http://localhost:8501
```

### 3.4 Knowledge the builder must preserve

- SMUD educational demo tone; always label estimates.
- Emergencies: stay **35 feet** away; call **911**, then SMUD emergency line.
- Cases are **demo-only** local JSON files, not real SMUD tickets.

---

## 4. Dependencies

### 4.1 Required Python packages (Streamlit target)

Pin reasonably in `requirements.txt`:

| Package | Purpose |
|---------|---------|
| `streamlit` | UI |
| `openai>=1.55.0` | LLM chat / extraction / explanations |
| `python-dotenv>=1.0.0` | Load `.env` |
| `pydantic>=2.9.0` | Input/output models |
| `httpx>=0.27.0` | smud.org search HTTP client |
| `pdfplumber>=0.11.0` | SMUD bill PDF text extraction |
| `beautifulsoup4>=4.12.0` | Optional HTML parse helpers / scraper |
| `pytest>=8.3.0` | Tests |
| `ruff>=0.8.0` | Lint (optional but recommended) |

### 4.2 Packages from the reference app that are **not** required

Do **not** add these unless you deliberately keep a FastAPI sidecar:

- `fastapi`, `uvicorn`, `jinja2`, `python-multipart` (unless used for something else)

### 4.3 External services

| Service | Endpoint / usage | Required? |
|---------|------------------|-----------|
| OpenAI Chat Completions | Model from `OPENAI_MODEL` (default `gpt-4o-mini`); JSON object responses for structured turns | Yes for chat-driven modules |
| smud.org search API | `GET https://www.smud.org/api/sitecore/Search/PageFullAjax?search={q}&page=1&categoryFilters=` — parse hit list; User-Agent e.g. `SMUD-Assistant-Educational-Demo/2.0` | Required for live incentive pages; optional fallback if down |
| Official SMUD web pages | Links only (streetlight form, outages, rebates, rates) | Link-out only |

### 4.4 Data loading

- Load JSON seed files at startup or via cached helpers (`@st.cache_data` is fine).
- Support a `last_updated` / `last_refreshed` banner from `metadata.json` when present.

---

## 5. Architecture (Streamlit mapping)

```
┌──────────────────────────────────────────────┐
│ Streamlit multipage UI                       │
│  Home · Bill · Report Issue · Incentives ·   │
│  Live Search · Equipment                     │
│  st.session_state = chat / form state        │
└──────────────────┬───────────────────────────┘
                   │
┌──────────────────▼───────────────────────────┐
│ Domain services (pure Python, unit-testable) │
│  bill_comparison · equipment · incentives    │
│  issue_reporting · emergency_router          │
│  streetlight_flow · power_theft_flow         │
│  smud_territory · bill_pdf · smud_search     │
│  llm (OpenAI wrapper) · summary_templates    │
└──────────────────┬───────────────────────────┘
                   │
┌──────────────────▼───────────────────────────┐
│ Seed JSON (data/) + local submitted_cases/   │
└──────────────────────────────────────────────┘
                   │
         OpenAI ───┴─── smud.org search (optional)
```

**Session:** Use `st.session_state` per module (replace in-memory cookie sessions from the reference app). Provide a **Reset conversation** button on each module page.

**Suggested session statuses:** `collecting` | `reported` | `complete` | `emergency`.

When status is `emergency`, block further normal intake and only show safety content + reset.

---

## 6. Functional requirements by module

### 6.1 Home / hub

- Show product name **SMUD Assistant** (or cohort-agreed brand) and one-line purpose.
- Cards or buttons to each module.
- Note: educational demo; not official SMUD production software.
- Optional: show data vintage from `metadata.json`.

### 6.2 Bill Comparison

**Collect (required before report):**

| Field | Type | Notes |
|-------|------|-------|
| `bill_amount` | float $ | Monthly bill |
| `kwh_usage` | float | Monthly kWh |
| `zip_code` | string | Must pass SMUD ZIP validation |
| `home_size_sqft` | int | |
| `occupants` | int | |
| `housing_type` | enum | `single_family`, `multifamily`, `condo`, `townhouse` (match reference models) |

**Inputs:** conversational collection **and/or** PDF upload.

**PDF rules (`pdfplumber`):**

- Extract text; fail clearly if scanned/too little text (&lt; ~20 chars).
- Regex for amount due / charges, kWh, ZIP (prefer `958|956|957`), optional address/sqft.
- Infer housing: apt/unit/suite → multifamily; condo → condo; else single_family.
- Need at least `bill_amount` or `kwh_usage` to proceed; apply reasonable defaults for missing sqft/occupants by housing type (as in reference).

**Processing:**

1. `require_smud_zip(zip_code)` — reject out-of-territory with clear message.
2. `cost_per_kwh = bill_amount / kwh_usage`.
3. Build benchmarks from `benchmarks.json`:
   - ZIP average **only if** `cohort_size >= minimum_cohort_size` (default **50**).
   - Similar-homes band (from seed).
   - SMUD service-area average (from seed).
4. Show plain-language summary with % differences and privacy note.
5. Status `reported` so user can ask follow-ups or re-upload.

**Disclaimer:** Benchmarks are illustrative / educational aggregates.

### 6.3 Report Issue (streetlight + power theft)

#### 6.3.0 UX mandate — friendly chat, not a complex form (CRITICAL)

This module failed early usability when it felt like a **complex form** instead of a helpful conversation. The Streamlit rebuild **must** implement Report Issue as a **user-friendly chat interface**.

**Product intent (from original Module 4 / demo script):**

> Provide a conversational assistant that guides customers through reporting issues safely and completely. Customers talk naturally — like texting a helpful neighbor — and the AI asks for missing details, then shows a summary to confirm before submit.

**Required UX behavior:**

| Rule | Requirement |
|------|-------------|
| Primary UI | `st.chat_message` + `st.chat_input` (or equivalent chat transcript). A long static form with all streetlight/theft fields visible at once is **rejected**. |
| One concern per turn | Ask **one** clear question at a time (or one short cluster with quick-reply chips). Do not list every schema enum in a wall of text. |
| Friendly tone | Plain language, short sentences, encouraging. No internal field names (`ud_number`, `property_location`) in user-facing copy unless explained simply. |
| Accept natural answers | User may paste a full address, say “yesterday”, or “I don’t know the pole number” — parse and advance; do not re-ask the same question in a loop. |
| Quick-reply chips | For enums (light type, problem, city/ZIP, yes/no contact, confirm), show clickable chips/buttons under the assistant message. Chips inject the next user answer. |
| Progress without overwhelm | Optional subtle progress (“Step 3 of ~10”) is OK; a 15-field form is not. |
| Confirm before submit | Show a **friendly summary** of what was collected; user must explicitly confirm (chip or “yes”) before creating a case. |
| Behind the scenes | Map chat answers into structured JSON that matches `dark_streetlight_schema.json` / `power_theft_schema.json`. Schemas drive validation, not the visible layout. |
| Optional fields | Offer skip (“I don’t know” / “Skip”) for UD number, email, comments, phone — and **honor skip** (no infinite re-prompt). |
| Errors | Soft correction (“I didn’t catch that ZIP — is it Sacramento 95814?”), not a red form-validation dump. |

**Forbidden patterns for Report Issue:**

- A single page with all required/recommended fields from `issue_forms.json` as Streamlit `st.text_input` / `st.selectbox` widgets.
- Pasting the full official SMUD streetlight form into the UI.
- Asking the user to “fill out light type, UD, problem, city, address, cross street, property type, location, name, phone, email, comments” in one message.
- Re-asking a field the user already answered in natural language (classic address / phone / UD loops).

**Allowed helpers (not a replacement for chat):**

- Quick-reply chips and confirm summary card.
- After submit, a read-only case receipt (case ID + summary).

#### 6.3.1 Universal safety gate (MUST run first)

Before any chat intake continues into streetlight/theft collection:

**Emergency issue types:**

- `downed_line`, `exposed_line`, `tree_on_line`, `damaged_equipment`

**Emergency keywords (substring match, case-insensitive):**

```
downed line, downed power, power line down, exposed wire, spark,
tree on line, tree touching line, live wire, damaged pole, broken support arm
```

**On emergency:**

- Set status `emergency`.
- **Do not** call submit / create case file.
- Show safety instructions from `emergency_contacts.json` (key `downed_line` / `exposed_line` / `tree_on_line`; map `damaged_equipment` → `downed_line`).
- Show phones: `911`, SMUD emergency `1-888-742-7683`, outage `1-888-456-7683`, hazardous streetlight business `1-877-622-7683` / after-hours `1-888-456-7683`.
- Link outage / streetlight URLs from seed JSON.

#### 6.3.2 Report type detection

Supported demo types:

| Detection | Behavior |
|-----------|----------|
| Dark street light | Streetlight guided / LLM flow |
| Power theft / meter tampering | Power theft guided / LLM flow |
| Pole graffiti | “Coming soon” + official URL only (no local case) |
| Unknown | Clarify: ask street light vs power theft vs emergency |

#### 6.3.3 Streetlight flow — required step order

Collect **through chat turns** in this order (one question per turn; chips for enums — not a multi-widget form):

1. `light_type` — enum from `dark_streetlight_schema.json` → `lightTypes`
2. `ud_number` — optional; allow skip
3. `problem_types` — one or more from `problemTypes`
4. `city_zip` — from `cityZips` (“City - ZIP”)
5. `address` — street number/name + suffix from `streetSuffixes`
6. `cross_streets` — optional-ish but collect
7. `property_type` — private vs public
8. `property_location` — from `privatePropertyLocations` or `publicPropertyLocations`
9. `contact_name`
10. `phone_number` — skippable; if skipped store placeholder `0000000000`
11. `email` — optional; may auto-skip
12. `additional_comments` — optional; may auto-skip
13. `confirm` — explicit user confirmation **required** before submit

**Rules:**

- Reject out-of-territory addresses (`require_smud_address`).
- Do **not** submit on address-only first message.
- Skipping UD / declining phone must **not** loop forever.
- After confirm → `submit_report` → show case ID.

#### 6.3.4 Power theft flow — required step order

1. `incident_date` — parse natural language; handle ambiguous dates; support relative (“yesterday”); year bounds from schema `minIncidentYear`/`maxIncidentYear`
2. `offender_name` — or unknown
3. `address_line1`
4. `address_line2` (optional)
5. `city`
6. `zip_code`
7. `location_type` — `home` | `business`
8. `incident_description`
9. `contact_permission` — `yes` | `no`
10. If yes: `preferred_contact_method` (`phone`|`email`) then `reporter_contact`
11. If no: skip contact details; proceed to confirm
12. `confirm` → submit

**Rules:**

- One-line full address paste must not re-ask street endlessly.
- “No contact” must advance to confirm without re-asking phone.
- Territory validation on address/ZIP.
- Imminent danger language → treat as emergency (911), not normal theft form.

#### 6.3.5 Case submission

On successful non-emergency submit:

1. Validate SMUD territory.
2. Generate case ID: `SMUD-{YYYYMMDD}-{6 hex uppercase}`.
3. Write `case_{case_id}.json` under `data/submitted_cases/` (or `CASES_DIR`).
4. Return tracking number = case_id, timestamp, official form URL from `issue_forms.json`, demo disclaimer: **not submitted to SMUD systems**.

### 6.4 Incentive Finder (catalog + live)

**Collect intent fields (with sensible defaults):**

- Equipment / project type (e.g. `ev_charger`, `ev_vehicle`, `heat_pump_water_heater`, `home_appliances`, HVAC, commercial types as in seed)
- Applicant type: homeowner / landlord / renter / business
- Fuel type when relevant
- Location / SMUD territory assumption
- Income-qualified flag when relevant

**Processing:**

1. Match programs in `incentives.json` (`find_incentives` scoring): category residential vs commercial; equipment overlap; applicant; fuel; territory; income flag.
2. Also run live `search_smud` with a tuned query; show top hits with titles/URLs.
3. EV vehicle queries should also surface charger-related programs.
4. Always show eligibility as **preliminary**; link `official_url`.

### 6.5 Incentive Finder — SMUD Live only

- Build search query from user language (appliances, EV charger, rebates, etc.).
- Call smud.org search API; if empty, try fallback queries.
- Use OpenAI to explain hits in plain English (no fabricated rebate amounts not in hits).
- Link to SMUD results page when useful.

### 6.6 Equipment Advisor

**Inputs:**

- One or more appliances from `tou_schedules.json` → `appliances` keys:
  - `dishwasher`, `clothes_dryer`, `clothes_washer`, `ev_charger`, `water_heater`, `pool_pump`
- Whether user currently runs during peak (weekdays **5 PM–8 PM**)

**Processing:**

- For each appliance: peak cost/hour, off-peak cost/hour from seed rates; estimate monthly savings if shifting off peak.
- Present peak schedule description from seed.
- Disclaimer: illustrative rates from seed JSON, not a binding bill quote.

---

## 7. Cross-cutting requirements

### 7.1 Territory validation

Implement rules from `smud_territory.json`:

1. Extract ZIP with `\b(\d{5})(-\d{4})?\b`.
2. If ZIP in `excluded_zips` → out.
3. If ZIP in `smud_zips` OR prefix in `smud_zip_prefixes` (`958`) → in.
4. If ZIP starts with `956`/`957` but not allowlisted → out.
5. Else → out.
6. If address text contains any `excluded_city_keywords` → out even if ZIP looks valid.

Use for: bill ZIP, issue address submit.

Official lookup link (display only): `official_lookup_url` in seed.

### 7.2 Privacy

- Benchmarks only when cohort ≥ `minimum_cohort_size` (50).
- No raw neighbor lists.
- Do not log full API keys; do not commit `.env`.

### 7.3 LLM usage

- If `OPENAI_API_KEY` missing/invalid: show clear setup message; rule-based report-issue path may still work if implemented.
- Structured turns: ask model for JSON `{ "reply": str, "extracted_fields": object, "ready_for_report": bool }` where applicable.
- **Server-side validation always wins** over LLM extractions (enums, ZIP, skips, confirm flags).

### 7.4 UX (Streamlit) — chat-first across modules

- **Default:** `st.chat_message` / `st.chat_input` for Bill, Report Issue, Incentives, Equipment.
- **Report Issue:** chat-first is **mandatory** (see §6.3.0). Do not fall back to a complex form.
- Quick-reply chips: `st.pills` / buttons that inject the next user message.
- File uploader for PDF on Bill Comparison (alongside chat).
- Reset button clears that module’s session state.
- Mobile-friendly layout; avoid requiring desktop-only controls.
- Structured field lists in this document describe **what to collect**, not **how to lay out a form**.

### 7.5 Disclaimers (show on every results view)

- Educational prototype for SMUD demonstration / cohort learning.
- Estimates and preliminary eligibility only.
- Issue cases are stored locally for demo and are **not** filed with SMUD.

---

## 8. Seed data (required)

Copy these files from the reference repo `app/data/` into the new Streamlit repo (recommended path `data/`):

| File | Required | Purpose |
|------|----------|---------|
| `benchmarks.json` | **Yes** | ZIP averages, similar homes, service-area avg, `minimum_cohort_size` |
| `rates.json` | **Yes** | Plan components, scraped competitor bills, peak text |
| `tou_schedules.json` | **Yes** | Peak window, rates, appliance kWh profiles |
| `incentives.json` | **Yes** | Program catalog for matching |
| `smud_territory.json` | **Yes** | ZIP allow/deny + excluded cities |
| `emergency_contacts.json` | **Yes** | Phones, URLs, safety instruction lists |
| `dark_streetlight_schema.json` | **Yes** | Streetlight enums / city-ZIP list |
| `power_theft_schema.json` | **Yes** | Theft form enums / year bounds |
| `issue_forms.json` | **Yes** | Official URLs + field metadata |
| `metadata.json` | Recommended | Scraper vintage + source URLs |

Create empty runtime folder:

- `data/submitted_cases/` (gitkeep only; ignore `case_*.json` in `.gitignore`)

### 8.1 Seed schemas (contracts the code must honor)

#### `smud_territory.json`

```json
{
  "smud_zip_prefixes": ["958"],
  "smud_zips": ["95608", "...", "95759"],
  "excluded_zips": ["91377", "95677", "..."],
  "excluded_city_keywords": ["los angeles", "roseville", "rocklin", "lincoln", "el dorado hills", "san francisco", "ventura"],
  "official_lookup_url": "https://myaccount.smud.org/manage/startservice/address"
}
```

#### `emergency_contacts.json` (keys)

- `emergency_phone`, `smud_emergency_phone`, `smud_outage_phone`
- `smud_emergency_url`, `smud_streetlight_url`
- `streetlight_hazardous_phone_business`, `streetlight_hazardous_phone_after_hours`
- `safety_instructions.downed_line|tree_on_line|exposed_line` → string arrays

#### `tou_schedules.json` (keys)

- `peak_hours.start/end/days/description`
- `rates.peak_rate_per_kwh`, `off_peak_rate_per_kwh`, `super_off_peak_rate_per_kwh`
- `appliances.<id>.{name,kwh_per_hour,typical_duration_hours}`

#### `benchmarks.json` (keys)

- `minimum_cohort_size` (50)
- `zip_averages.<zip>.{avg_kwh,avg_bill,cohort_size}`
- `similar_homes` / `smud_service_area` structures as in reference file
- `privacy_note`

#### `incentives.json` program object

Each `programs[]` item must support at least:

`id`, `name`, `category`, `equipment_types[]`, `fuel_types[]`, `applicant_types[]`, `requires_smud_territory`, `income_qualified`, `incentive_min`, `incentive_max`, `eligibility`, `required_documents[]`, `contractor_required`, `application_steps[]`, `deadline`, `official_url`

#### `dark_streetlight_schema.json`

Enums: `lightTypes`, `problemTypes`, `cityZips`, `streetSuffixes`, `privatePropertyLocations`, `publicPropertyLocations`

#### `power_theft_schema.json`

`months`, `locationTypes`, `contactPermission`, `preferredContactMethods`, `evidenceTypes`, `severityLevels`, `minIncidentYear`, `maxIncidentYear`

### 8.2 Seed refresh (optional tooling)

Reference scraper refreshes rates/rebates/contacts from smud.org. Optional for cohort: a `scripts/refresh_smud_data.py`. Not required for MVP if seed JSON is copied as-is.

---

## 9. Data models (implement as Pydantic)

Minimum models to mirror:

**Bill:** `BillComparisonInput`, `BenchmarkResult`, `BillComparisonResult`

**Issue:** `IssueType` enum (include all reference values), `EMERGENCY_ISSUES` set, `IssueReportInput`, `EmergencyResponse`, `IssueReportResult`

**Incentives:** `ApplicantType`, `EquipmentType`, `FuelType`, query + match + result models

**Equipment:** `EquipmentAdvisorInput`, `ApplianceCost`, `EquipmentAdvisorResult`

**Chat helpers (required for Report Issue and recommended elsewhere):** message role/content, optional `choices` for chips, session status

---

## 10. Suggested Streamlit repo layout

```
Home.py
pages/
  1_Bill_Comparison.py
  2_Report_Issue.py
  3_Incentive_Finder.py
  4_Incentive_Live.py
  5_Equipment_Advisor.py
services/
  bill_comparison.py
  bill_pdf.py
  equipment.py
  incentives.py
  incentives_orchestrator.py   # optional
  smud_search.py
  issue_reporting.py
  streetlight_flow.py
  power_theft_flow.py
  smud_territory.py
  llm.py
  summary_templates.py
models/
  ...
data/
  *.json (seed)
  submitted_cases/.gitkeep
tests/
  ...
requirements.txt
.env.example
README.md
```

---

## 11. Environment and configuration checklist

| Item | Required |
|------|----------|
| `.env.example` with `OPENAI_API_KEY`, `OPENAI_MODEL` | Yes |
| `.gitignore` includes `.env`, `.venv`, `__pycache__`, `data/submitted_cases/case_*.json` | Yes |
| README: Python version, venv, `streamlit run`, module overview, disclaimer | Yes |
| Seed JSON committed | Yes |
| No secrets in git | Yes |

---

## 12. Acceptance criteria

Build is done when **all** of the following pass:

### Bill Comparison

- [ ] Rejects out-of-territory ZIP with clear message
- [ ] Computes cost/kWh and shows ZIP benchmark only when cohort ≥ 50
- [ ] Shows similar-home and service-area comparisons from seed
- [ ] PDF upload extracts amount and/or kWh from a text PDF (or fails clearly on scanned PDF)
- [ ] Results labeled as estimates

### Report Issue

- [ ] **Chat UI only** — no multi-field streetlight/theft form page; uses chat transcript + chips
- [ ] Assistant greets and asks questions **one at a time** in friendly language
- [ ] User can answer in natural language; fields extract without forcing form widgets
- [ ] “Downed power line” / keyword emergencies show safety + phones and **do not** create a case file
- [ ] Streetlight happy path with confirm summary creates `SMUD-…` case JSON
- [ ] Power theft “no contact” reaches confirm without phone loop
- [ ] UD skip / phone decline do not re-ask forever
- [ ] Full one-line address does not restart the address questions
- [ ] Out-of-territory address rejected on submit (soft chat message)
- [ ] Pole graffiti shows coming-soon + link, no case
- [ ] Reset clears emergency/intake state

### Incentives

- [ ] Catalog match returns programs for EV charger / heat pump / appliances style queries
- [ ] Out-of-territory / mismatched queries do not falsely claim approval
- [ ] Live search page returns hits or a graceful empty/fallback message
- [ ] Official URLs shown; preliminary eligibility disclaimer present

### Equipment

- [ ] Selecting appliances + peak usage yields per-appliance costs and savings estimate
- [ ] Peak window described as weekdays 5–8 PM from seed

### Engineering

- [ ] `pytest` covers territory, emergency router, bill compare, incentive match, equipment math, and at least one streetlight + one power-theft flow path
- [ ] App runs with `streamlit run Home.py` after `pip install -r requirements.txt`
- [ ] Missing OpenAI key fails gracefully with setup instructions

### Demo conversation starters (manual QA)

- Bill: “My bill was $145 for 750 kWh, ZIP 95814, single family ~1800 sqft, 4 people.”
- Issue: “There's a streetlight out on 21st Street.” / separately “downed power line”
- Incentives: “EV charger incentive — I'm a homeowner in Folsom.”
- Equipment: “I run my EV charger and dryer around 6 PM on weekdays.”

---

## 13. Out of scope (do not build unless asked)

- Module 5 Carbon Calculator
- Real SMUD OMS / Google Form production submit
- User accounts / OAuth
- Weather API
- Neighbor-level non-aggregated data
- FastAPI/Jinja parity UI
- Vercel-specific FastAPI adapter (Streamlit Cloud or local is fine; document chosen host)

---

## 14. Reference mapping (for humans copying assets)

| Concern | Reference path in FastAPI repo |
|---------|--------------------------------|
| Domain services | `app/services/*.py` |
| Models | `app/models/*.py` |
| Seed JSON | `app/data/*.json` |
| Original product requirements | `docs/requirements.md` |
| Architecture notes | `docs/architecture.md` |
| Demo script | `docs/demo-script.md` |
| Verified pytest themes | `docs/test-results.md`, `tests/` |

**Builder instruction:** Prefer re-implementing services cleanly for Streamlit rather than importing FastAPI route modules. Behavior must match this document and the seed contracts.

---

## 15. Definition of done for the cohort AI build

1. New repo contains Streamlit multipage app + services + seed data + tests + README.
2. All modules in §1 work end-to-end locally.
3. §12 acceptance checklist completed.
4. No FastAPI dependency required to run the demo.
5. README states prerequisites (§3), dependencies (§4), and how to set `OPENAI_API_KEY`.

---

## Glossary

| Term | Meaning |
|------|---------|
| TOU | Time-of-Use / Time-of-Day rate |
| OMS | Outage Management System (not integrated in demo) |
| Cohort | Anonymized household group size for a benchmark cell |
| Case ID | Demo tracking id `SMUD-YYYYMMDD-XXXXXX` |
| Chip | Quick-reply button that sends a canned user answer |
