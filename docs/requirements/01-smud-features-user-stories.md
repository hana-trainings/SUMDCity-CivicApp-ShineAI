# 01 - SMUD Features & User Stories

| | |
|---|---|
| **Audience** | Trainer and student developers building stories |
| **Source of truth** | [source/smud-streamlit-rebuild-requirements.md](source/smud-streamlit-rebuild-requirements.md). Section numbers like "§6.3.3" point there |
| **Related docs** | [00 Consolidated](00-consolidated-requirements.md) · [02 UI/UX](02-ui-ux-requirements.md) · [03 Non-functional](03-non-functional-requirements.md) · [04 City](04-city-features-placeholder.md) |

How to read a story: **As a** (who) **I want** (what) **so that** (why), then acceptance criteria (AC).
A story is done only when every AC passes, the screen follows doc 02, and the tests in doc 03 NFR-TEST pass.

Story ID prefixes: **CORE** = shared foundation used by SMUD and City · **SMUD** = SMUD features · **CITY** = reserved for doc 04.

---

## Epic E0 - Shared foundation (CORE)

### CORE-01 App shell and navigation
**As a** visitor **I want** one app with clear sections **so that** I can find SMUD and City tools in one place.
- AC1 `app/streamlit_app.py` registers pages with `st.navigation` in sections: **Home**, **SMUD**, **Rancho Cordova** (City section shows the coming-soon page until doc 04 is built).
- AC2 Page config: title "Civic App", icon `:material/location_city:`, `layout="centered"` (decision D4).
- AC3 Every page renders the shared app header and footer disclaimer from `app/components` (doc 02 §5).
- AC4 Page paths live only in `app/config/routes.py`.

### CORE-02 Settings and setup message
**As a** student running the app **I want** a clear message when a key is missing **so that** I can fix my setup alone.
- AC1 Settings read `OPENAI_API_KEY`, `OPENAI_MODEL` (default `gpt-4o-mini`) and optional `CASES_DIR` from `st.secrets` or `.env` (source §3.2).
- AC2 The Supabase settings are **no longer required** for the app to start (decision D2).
- AC3 If `OPENAI_API_KEY` is missing, the app still opens. LLM-driven chat shows the **Setup needed** card (doc 02 S8) naming the missing setting, never its value (source §7.3, §12 Engineering).
- AC4 Rule-based paths keep working without the key: territory checks, safety gate, equipment math, catalog matching.
- AC5 `.env.example` and `.streamlit/secrets.toml.example` list the new settings with empty values.

### CORE-03 Seed data loader
**As a** developer **I want** one cached loader for seed JSON **so that** no page hard-codes rates or rebates.
- AC1 (done 2026-11-27) The 10 seed files from source §8 plus `issue_keywords.json` are in `data/smud/`, with the corrections listed in `data/README.md`; `data/submitted_cases/.gitkeep` exists; `.gitignore` ignores `data/submitted_cases/case_*.json`.
- AC2 `app/services/seed_data.py` has `load_json(path)` (e.g. `load_json("smud/benchmarks.json")`) cached with `functools.lru_cache`, so services stay plain Python and test without Streamlit. A missing file raises an error naming the file.
- AC3 `metadata.json` vintage is available to pages as a "Data last updated" date (source §4.4).
- AC4 No rate, ZIP, phone, program or emergency keyword is typed in Python; services read them from `data/`.

### CORE-04 SMUD territory check
**As a** customer **I want** to be told kindly when my address is outside SMUD **so that** I don't get wrong results.
- AC1 `app/services/territory.py` implements source §7.1 rules 1 to 6 exactly (ZIP regex, excluded ZIPs, allowlist and `958` prefix, `956`/`957` rule, excluded city keywords).
- AC2 Returns a result with `in_territory: bool`, the ZIP found, and a plain-English reason.
- AC3 The official lookup URL from the seed is shown on out-of-territory messages (display only).
- AC4 Unit tests cover each rule, including "Roseville 95661" (excluded city) and a 958xx ZIP.
- AC5 Provides a helper that filters a list of "City - ZIP" choices to in-territory ones (used for streetlight city chips, SMUD-303).

### CORE-05 LLM wrapper
**As a** developer **I want** one small OpenAI wrapper **so that** every module calls the model the same safe way.
- AC1 `app/services/llm.py` exposes a function that takes a system prompt and message history and returns a parsed JSON object `{ "reply": str, "extracted_fields": object, "ready_for_report": bool }` (source §7.3).
- AC2 Uses JSON response format and the model from settings; has a timeout.
- AC3 On any API error it returns a friendly fallback reply and logs the error type only (no key, no message content).
- AC4 Callers must validate `extracted_fields` against enums and rules before using them (NFR-LLM-02).
- AC5 Tests mock the client; no network in unit tests.

### CORE-06 Chat kit component
**As a** developer **I want** a reusable chat panel **so that** all modules look and behave the same.
- AC1 `app/components/chat.py` renders the transcript (`st.chat_message`), quick-reply chips (`st.pills`), the input (`st.chat_input`), a **Start over** button and an optional progress caption (doc 02 §7).
- AC2 Chat state is stored per module in `st.session_state` under a module key (e.g. `smud_issue`), with `messages`, `status` (`collecting` | `reported` | `complete` | `emergency`) and `fields` (source §5).
- AC3 A chip click is handled exactly like a typed answer (same handler).
- AC4 **Start over** clears only that module's state.
- AC5 Assistant messages can carry `choices` (chips) and an optional rich block (summary card, receipt, results) (source §9 chat helpers).

### CORE-07 Style system
**As a** user **I want** a professional, consistent look **so that** I trust the app.
- AC1 `.streamlit/config.toml` matches doc 02 §3 tokens exactly (theme, sidebar, chart colors, font).
- AC2 `app/components/style.py` injects the shared CSS once per run, styling only `.st-key-*` containers and `ca-` classes (doc 02 §4).
- AC3 Components listed in doc 02 §5 exist and are used by pages; pages contain no CSS or raw HTML styling.
- AC4 Passes the doc 02 §11 UI checklist on desktop and 390px width.

---

## Epic E1 - Home / hub

### SMUD-101 Home hub
**As a** visitor **I want** a clear landing page **so that** I can pick the right tool fast (source §6.1).
- AC1 Hero: product name, one-line purpose, short "educational demo, not official SMUD or City software" note.
- AC2 Module cards for the five SMUD tools (Bill Comparison, Report an issue, Incentive Finder, Incentive live search, Equipment Advisor) and one City card marked "Coming soon". Each card: icon, title, one-line description, action button (doc 02 S1).
- AC3 A visible **"Power line down? Call 911"** safety strip linking to the Report Issue page.
- AC4 "Data last updated" caption from `metadata.json` when present.

---

## Epic E2 - Bill Comparison (§6.2)

### SMUD-201 Collect bill details by chat
**As a** SMUD customer **I want** to describe my bill in plain words **so that** I don't fill in a form.
- AC1 Collects `bill_amount`, `kwh_usage`, `zip_code`, `home_size_sqft`, `occupants`, `housing_type` (`single_family`, `multifamily`, `condo`, `townhouse`) through chat.
- AC2 A single message like the demo starter ("My bill was $145 for 750 kWh, ZIP 95814, single family ~1800 sqft, 4 people.") fills all fields at once and goes straight to results.
- AC3 Missing fields are asked one at a time; housing type is offered as chips. `townhouse` uses the single-family benchmark group and defaults (`benchmarks.json` → `housing_type_benchmark_group`, `housing_defaults`).
- AC4 Out-of-territory ZIP gets a soft chat message with the lookup link; no results are produced (source §12).

### SMUD-202 Upload a bill PDF
**As a** customer **I want** to upload my SMUD bill PDF **so that** the app reads the numbers for me.
- AC1 A PDF uploader sits above the chat in an expander "Have a PDF bill? Upload it" (doc 02 S2).
- AC2 `app/services/smud/bill_pdf.py` uses `pdfplumber` and the regex rules in source §6.2 (amount, kWh, ZIP preferring `958|956|957`, optional address/sqft; housing inference from apt/unit/suite/condo).
- AC3 Fewer than ~20 characters of text → clear message "This looks like a scanned bill. Please type your numbers instead."
- AC4 Needs `bill_amount` or `kwh_usage` to proceed; fills defaults for missing sqft/occupants from `benchmarks.json` → `housing_defaults`, and tells the user which values were assumed.
- AC5 Extracted values are shown back in chat for the user to correct before results.

### SMUD-203 Comparison results
**As a** customer **I want** to see how my bill compares **so that** I know if it's high.
- AC1 Computes `cost_per_kwh = bill_amount / kwh_usage`.
- AC2 ZIP average shown **only if** `cohort_size >= minimum_cohort_size` (default 50); otherwise says the ZIP group is too small to share.
- AC3 Shows similar-homes and service-area comparisons from `benchmarks.json` with % differences in plain language.
- AC4 Results render inside the assistant message: metric tiles, a horizontal bar chart (you vs benchmarks), a short summary, the privacy note and the estimate disclaimer (doc 02 S2).
- AC5 Status becomes `reported`; the user can ask follow-ups or upload another bill.

---

## Epic E3 - Report Issue (§6.3) — chat only

> **Critical:** Report Issue is a friendly chat. A page with all streetlight or theft fields as widgets is **rejected** (source §6.3.0 forbidden patterns).

### SMUD-301 Report Issue chat and type detection
**As a** customer **I want** to tell the assistant what's wrong in my own words **so that** reporting feels like texting a helpful neighbor.
- AC1 Assistant greets and offers chips: "Streetlight out", "Power theft", "Power line down", "Something else".
- AC2 Detects type (source §6.3.2): dark streetlight → SMUD-303; power theft / meter tampering → SMUD-304; pole graffiti → SMUD-306; unknown → asks streetlight vs power theft vs emergency.
- AC3 Every user message passes through the safety gate (SMUD-302) **before** any other handling.
- AC4 One question per turn, friendly short sentences, no internal field names in copy (source §6.3.0 table).
- AC5 Soft corrections, e.g. "I didn't catch that ZIP. Is it Sacramento 95814?"; never a red validation dump.

### SMUD-302 Safety gate and emergency panel
**As a** customer facing danger **I want** immediate safety instructions **so that** I stay safe.
- AC1 Emergency types and keywords from `data/smud/issue_keywords.json` → `emergency` (same lists as source §6.3.1; case-insensitive substring) trigger emergency mode. Imminent-danger language in a theft report also triggers it (source §6.3.4).
- AC2 Status becomes `emergency`; **no case file is written**; the normal chat input is replaced by the emergency panel (doc 02 S3 emergency state).
- AC3 Panel shows: "Move at least 35 feet away", safety instructions from `emergency_contacts.json` (`damaged_equipment` → `downed_line` instructions), and phones as tappable links: **911**, SMUD emergency 1-888-742-7683, outage 1-888-456-7683, hazardous streetlight 1-877-622-7683 / after hours 1-888-456-7683, plus outage and streetlight URLs from the seed.
- AC4 Only **Start over** leaves emergency mode.

### SMUD-303 Streetlight flow
**As a** customer **I want** the assistant to collect streetlight details step by step **so that** my report is complete.
- AC1 Collects in order (source §6.3.3): light type → UD number (skippable) → problem type(s) → city/ZIP → address → cross streets → property type → property location → name → phone (skippable; stored as `0000000000`) → email (optional) → comments (optional) → confirm.
- AC2 Enum steps show chips from `dark_streetlight_schema.json`; skippable steps show a **Skip** chip. City/ZIP chips are filtered through the territory check (CORE-04 AC5), so out-of-territory entries in the seed (e.g. Roseville) are never offered.
- AC3 Natural answers advance: a one-line full address fills address fields and does not restart address questions; "I don't know the pole number" counts as skip.
- AC4 Skip and decline are honored; no field is asked twice after a valid answer or skip.
- AC5 Progress caption "Step n of ~13".
- AC6 The first message being only an address does **not** submit.
- AC7 Out-of-territory address → soft chat message, no submit.

### SMUD-304 Power theft flow
**As a** customer **I want** to report power theft privately **so that** SMUD can look into it.
- AC1 Collects in order (source §6.3.4): incident date (natural language and relative dates; year within schema bounds; ambiguous dates confirmed) → offender name or unknown → address line 1 → line 2 (optional) → city → ZIP → home/business → description → contact permission → if yes: phone/email then contact value; if no: skip to confirm.
- AC2 "No contact" goes straight to confirm without asking for a phone.
- AC3 A one-line address paste fills the address steps.
- AC4 Territory check on address/ZIP before submit.

### SMUD-305 Confirm and submit case
**As a** customer **I want** to check my details and get a case number **so that** I know my report was saved.
- AC1 Before submit, the **confirm card** lists collected answers in friendly labels with **Submit report** and **Change something** chips (doc 02 §5).
- AC2 Submit only after explicit confirmation (chip or "yes").
- AC3 Case ID format `SMUD-YYYYMMDD-XXXXXX` (6 uppercase hex); file `case_<case_id>.json` in `data/submitted_cases/` or `CASES_DIR`; JSON matches the streetlight or power theft schema (source §6.3.5).
- AC4 The **case receipt** shows case ID, timestamp, official form URL from `issue_forms.json`, and "This demo did not send your report to SMUD."
- AC5 Status becomes `complete`; **Start over** begins a new report.

### SMUD-306 Pole graffiti (coming soon)
- AC1 Pole graffiti requests show a short "coming soon" message with the official URL; no case is created.

---

## Epic E4 - Incentive Finder (§6.4)

### SMUD-401 Match programs from the catalog
**As a** customer **I want** to describe my project **so that** I see rebates I might qualify for.
- AC1 Chat collects project/equipment type, applicant type (homeowner/landlord/renter/business), fuel type when relevant, location, and income-qualified flag when relevant, using defaults and chips.
- AC2 `find_incentives` scores `incentives.json` programs by category, equipment, applicant, fuel, territory and income flag (source §6.4).
- AC3 EV vehicle questions also surface charger programs.
- AC4 Results show program cards (doc 02 §5) with amount range, eligibility, documents, steps, deadline and the **Official page** link; each is labelled **Preliminary**.
- AC5 Out-of-territory or mismatched queries never claim approval.

### SMUD-402 Live smud.org results in the Finder
- AC1 Alongside catalog matches, runs a tuned `search_smud` query and lists top hits (title, link).
- AC2 If smud.org fails or times out, catalog results still show with a short "Live results unavailable" note.

---

## Epic E5 - Incentive live search (§6.5)

### SMUD-501 Live search with plain-English explanation
**As a** customer **I want** to search smud.org in plain words **so that** I get current information explained simply.
- AC1 Builds a query from the user's words; calls the smud.org search API (source §4.3) with the agreed User-Agent; tries fallback queries if empty.
- AC2 OpenAI explains the hits in plain English and **only uses facts present in the hits** (no invented amounts).
- AC3 Shows hits as result rows with links and a link to the full SMUD results page.
- AC4 Empty or failed search shows a graceful message with the smud.org rebates link.

---

## Epic E6 - Equipment Advisor (§6.6)

### SMUD-601 Peak vs off-peak savings
**As a** customer **I want** to know how much I'd save by shifting appliances off peak **so that** I can lower my bill.
- AC1 Chat collects appliances (chips from `tou_schedules.json`: dishwasher, clothes dryer, clothes washer, EV charger, water heater, pool pump) and whether they run during peak (weekdays 5 PM to 8 PM).
- AC2 Demo starter "I run my EV charger and dryer around 6 PM on weekdays." selects both appliances and peak usage.
- AC3 For each appliance: peak cost/hour, off-peak cost/hour and estimated monthly savings, all from `tou_schedules.json` rates (2026 summer Time-of-Day prices; see `data/README.md`). A test checks that savings are greater than $0 for an appliance run at peak.
- AC3a Hours counted at peak are capped at the peak window length (3 hours, from `peak_hours`); savings use weekdays only (about 22 per month). Example: an EV charger with a 4-hour session saves on 3 peak hours, not 4.
- AC4 Results: a table with currency columns, a total savings metric and the peak window description from the seed.
- AC5 Disclaimer: illustrative rates, not a bill quote.

---

## Epic E7 - Data maintenance (source §8.2) — planned

### SMUD-701 Data refresh tool (trainer only)
**As the** trainer **I want** one command that checks smud.org and shows what changed in our SMUD data **so that** rates, rebates, phones and links stay current without breaking the app.
- Full requirements, validation rules and acceptance criteria: [05 - SMUD Data Refresh Tool](05-smud-data-refresh-tool.md).
- Key points: command line only (never an app button); preview by default, writes only with `--apply`; label-anchored parsing (the old scraper read "Off-Peak" as the peak rate); validation blocks bad rates and phones; never deletes keys or invents programs; offline tests from saved pages.
- Status: **specified, build later.**

---

## Demo conversation starters (manual QA, source §12)

| Module | Starter |
|---|---|
| Bill | "My bill was $145 for 750 kWh, ZIP 95814, single family ~1800 sqft, 4 people." |
| Issue | "There's a streetlight out on 21st Street." and, separately, "downed power line" |
| Incentives | "EV charger incentive — I'm a homeowner in Folsom." |
| Equipment | "I run my EV charger and dryer around 6 PM on weekdays." |

Show these as **suggestion chips** before the first message on each module page (doc 02 §7).
