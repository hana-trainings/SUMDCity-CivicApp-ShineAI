# 04 - Rancho Cordova City Features

| | |
|---|---|
| **Status** | Approved for build, 2026-11-27. Base app (trainer): shared City pieces, RanchoFix, RanchoGreen, permit data refresh tool. Students: RanchoPermit, RanchoGrant and extensions |
| **City** | City of Rancho Cordova, California (doc 00 Q1 answered: yes) |
| **Story IDs** | `CITY-0xx` shared · `CITY-1xx` RanchoFix · `CITY-2xx` RanchoGreen · `CITY-3xx` RanchoPermit · `CITY-4xx` RanchoGrant · `CITY-7xx` data refresh (doc 06) |
| **Related docs** | [00 Consolidated](00-consolidated-requirements.md) · [02 UI/UX](02-ui-ux-requirements.md) · [03 Non-functional](03-non-functional-requirements.md) · [06 City Data Refresh Tool](06-city-data-refresh-tool.md) · [Work planner](../planning/rancho-work-planner.md) · [Student stories](../planning/rancho-student-stories.md) |

This document holds the City **feature requirements** and the **trainer (base app) stories**.
Student stories, with acceptance criteria and AI prompts, are in
[`docs/planning/rancho-student-stories.md`](../planning/rancho-student-stories.md); who builds what and in which order is in the
[work planner](../planning/rancho-work-planner.md).

---

## 1. Goals

1. Add four City tools to the same app, each with an official City partner in mind:

   | Feature | Page title | What it does | City partner |
   |---|---|---|---|
   | **RanchoFix AI** | Report a street problem | Photo of a pothole, damaged sidewalk, graffiti or illegal dumping → AI names the problem, drafts a description, suggests the department, saves a demo service request | Public Works |
   | **RanchoGreen AI** | Recycling helper | Photo or name of an item → which cart or drop-off it belongs in, with local rules and drop-off places | Public Works, Waste and Recycling |
   | **RanchoPermit AI** | Permit helper | Answers "Do I need a permit for…?" and builds a personal checklist of documents and next steps | Community Development (Building and Safety) |
   | **RanchoGrant AI** | Grant navigator | Helps community groups find City funding, check preliminary eligibility, build a checklist and draft a proposal | Community Enhancement & Investment Fund (CEIF) |

2. Teach the **photo AI** pattern (vision model) in addition to the chat patterns students already know from SMUD.
3. Keep the SMUD rule: **the AI suggests, our data decides.** Departments, carts, permits, eligibility and deadlines come from
   JSON in `data/city/`, never from the model.
4. Never send anything to the City. Service requests are saved as local JSON with a **demo reference number**.
5. Same look, chat panel, safety habits and tests as the SMUD features.

## 2. Users

| Persona | Who | Main needs |
|---|---|---|
| **Resident** | Rancho Cordova resident, including teens using the app in class | Report a street problem fast; sort trash correctly; understand permits before starting a home project |
| **Community organization** | Volunteer or staff member of a local nonprofit, school group or club | Find City funding, know if they likely qualify, what to submit and when |
| **Trainer** | Builds the base app and the data refresh tool | Clean shared pieces students can copy; accurate, refreshable data |
| **Student developer** | Cohort member | Small stories (3 to 5 points, 2 to 4 hours with AI help), clear prompts, offline tests |

No sign-in. No database (decision D6 in doc 00).

## 3. What all City features share

### 3.1 Rules that already apply

- **UI/UX:** doc 02 in full. City pages use `accent-city` (`#4338CA`) and the **Rancho Cordova** navigation section.
- **Non-functional:** doc 03 in full, plus the new City rules NFR-IMG, NFR-MOD and NFR-CITY (doc 03).
- **Shared foundation:** CORE-01 to CORE-07 (doc 01): shell, settings, seed loader, LLM wrapper, chat kit, style system.
- **Code layout:** pages `app/views/city_*.py`, services `app/services/city/`, models `app/models/city_*.py`,
  components `app/components/city_*.py`, data `data/city/`.

### 3.2 New shared pieces (trainer, Phase 0)

| Piece | File | Behavior |
|---|---|---|
| **Photo input** | `app/components/photo.py` | `photo_input(key)`: an expander "Add a photo" with two tabs, **Take photo** (`st.camera_input`) and **Upload photo** (`st.file_uploader`, JPG/PNG/WEBP). Shows a small preview and the reminder "Please don't include faces or license plates." Returns image bytes or `None` |
| **Image prep** | `app/services/images.py` | Checks type and size (max 5 MB), opens with Pillow, removes all metadata (including GPS location), shrinks the long side to 1024 px, returns JPEG bytes. Unreadable files (for example iPhone HEIC) get a friendly "Please upload a JPG or PNG" message |
| **Vision helper** | `app/services/vision.py` | `classify_image(image, labels, instructions) -> VisionResult(label, confidence, description)`. One OpenAI call (model from settings; `gpt-4o-mini` reads images), JSON mode. **Any label not in `labels` becomes `"unknown"`.** Confidence below 0.6 counts as unsure. Mocked in tests |
| **Content check** | `app/services/moderation.py` | `is_allowed(text=None, image=None) -> bool` using OpenAI's moderation endpoint (`omni-moderation-latest`, free, handles text and images). Runs on every City photo and every typed City message **before** any other AI call. Flagged → polite message, nothing saved. If the check itself fails, photos are refused ("Photo check is unavailable right now, please describe it in words") and text continues to the rule-based steps |
| **City area check** | `app/services/city/city_area.py` + `data/city/city_area.json` | ZIP 95670 or 95742 → "in Rancho Cordova". 95655, 95827, 95830 → "may be outside City limits (Sacramento County or City of Sacramento); please confirm" (the request can still be saved, with that note). Any other ZIP → "outside Rancho Cordova", shows County 311 and City of Sacramento 311 info. A ZIP is only a hint: the official answer is the City limits map |
| **City demo cases** | `app/services/city/city_cases.py` | Saves a request as `data/submitted_cases/city_<id>.json` (same folder and `CASES_DIR` rule as SMUD). ID format **`RCC-YYYYMMDD-XXXXXX`** (6 random uppercase hex). The receipt always says the number is **not real** and nothing was sent to the City |
| **City contacts** | `data/city/city_contacts.json` | Phone numbers, emails, addresses and hours for City Hall, Public Works (24-hour line), Permit Services, Code Enforcement, CEIF, Atlas Disposal, Sacramento County HHW sites, plus 911. Every entry has `source_url` and `verified_on` |

### 3.3 Shared chat behavior

- Every City page uses `chat_panel` and the same greeting → chips → one question per turn pattern (doc 02 §7).
- Photo pages put `photo_input` **above** the chat (same place as the PDF upload on Bill comparison). A new photo starts a new
  turn: the assistant says what it sees and asks the user to confirm.
- The user can always **correct the AI** with chips ("That's not right" → choose from the list).
- Typing instead of a photo always works.
- System prompts keep the assistant on its tool's topic, friendly and suitable for all ages (NFR-LLM-05).
- **Data freshness (decision 2026-11-27):** every City page shows "Data last refreshed: <date>" under the page header with a tooltip (`help=`): "This information was copied from official City pages on <date>. It may have changed since then. Check the official page or call the City before you rely on it." The date is the file's `last_updated`. We don't chase future grant cycle dates; this label makes clear the data may not be the latest.

### 3.4 Disclaimers (City)

Doc 02 §9.3 is extended:

- Chat line on City pages: "Educational demo. Not official City of Rancho Cordova software. Demo reference numbers are not real and nothing is sent to the City."
- RanchoFix receipt: "**Demo reference number RCC-…** This is not a real City number. Your request was saved on this computer for the demo and was **not** sent to the City. To report it for real, use Rancho Cordova Connect."
- Permit and grant answers end with "Preliminary information only. Confirm with the City before you start or apply."

### 3.5 Acceptance criteria — shared trainer stories

#### CITY-001 City navigation and Home cards (3 pts)
- AC1 `routes.py` lists the four City pages; the Rancho Cordova section replaces the single coming-soon page.
- AC2 Pages not built yet render the coming-soon panel with the feature name.
- AC3 Home shows a "Rancho Cordova" heading with four cards (icon, title, one line, button), keyed `card-city-*`.

#### CITY-002 City area check (3 pts)
- AC1 `city_area.json` holds `core_zips`, `shared_zips`, messages and outside-area contacts; nothing hard-coded.
- AC2 `check_city_area(text)` returns `inside` | `maybe` | `outside` | `no_zip` plus a plain message.
- AC3 Unit tests for each result, including a ZIP inside a street address and a ZIP+4.

#### CITY-003 Photo input, image prep and vision helper (5 pts)
- AC1 `photo_input`, `images.prepare()` and `vision.classify_image()` as in §3.2; `pillow` pinned in `requirements.txt`.
- AC2 Metadata (EXIF, GPS) is gone after `prepare()` (test with an image that has GPS data).
- AC3 Files over 5 MB or of another type are refused with a friendly message; nothing is written to disk.
- AC4 `classify_image` maps any label outside the given list to `unknown`; tests mock the OpenAI call.

#### CITY-004 Content check (3 pts)
- AC1 `moderation.is_allowed()` as in §3.2, used by every City page before other AI calls.
- AC2 Flagged content shows "I can only help with [tool topic]. Please try a different photo or question." and saves nothing.
- AC3 Tests cover allowed, flagged and API-failure paths (mocked).

#### CITY-005 City demo cases (3 pts)
- AC1 `new_city_id()` returns `RCC-YYYYMMDD-XXXXXX`; `save_city_case(feature, record)` writes `city_<id>.json` with `sent_to_city: false`.
- AC2 `.gitignore` ignores `data/submitted_cases/city_*.json`.
- AC3 Receipt component `city_receipt(id, lines)` shows the §3.4 receipt disclaimer.

#### CITY-006 City seed data v1 (5 pts) — done 2026-11-27
- AC1 `data/city/` holds `city_area.json`, `city_contacts.json`, `fix_categories.json`, `fix_safety.json`, `waste_guide.json`, `grants.json` and the `permits.json` skeleton (8 base projects, hand-written fields filled; official fields filled by the first refresh run, doc 06).
- AC2 Every phone, hour and URL was checked in a browser; each entry has `source_url` and `verified_on`.
- AC3 `data/README.md` has a `city/` section (inventory, sources, change log); a unit test loads every City file through `load_json`.

#### CITY-007 City disclaimers (2 pts)
- AC1 `CITY_CHAT_DISCLAIMER` (text in §3.4) shows under the input on City chat pages; SMUD pages keep theirs.
- AC2 Doc 02 §9.3 and page smoke tests updated.

---

## 4. Feature: RanchoFix AI (Report a street problem) — base app, trainer

### 4.1 Flow

```
Photo (or text) ─► content check ─► safety gate ─► AI: category + description
   ─► user confirms or picks category (chips) ─► location (address / cross streets + ZIP) ─► City area check
   ─► optional details and contact ─► review card (edit description) ─► Submit ─► save JSON ─► receipt with RCC- number
```

### 4.2 Categories (base) — `data/city/fix_categories.json`

| `id` | Label | Department (from data) | Notes |
|---|---|---|---|
| `pothole` | Pothole or road damage | Public Works | |
| `sidewalk` | Damaged sidewalk or curb | Public Works | Trip hazards: suggest a cone or marker is the City's job, never the resident's |
| `graffiti` | Graffiti | Public Works (916-851-8710) | Graffiti on public property is reported through Rancho Cordova Connect. Never ask the user to remove it |
| `illegal_dumping` | Illegal dumping | Neighborhood Services (Code Enforcement) | Department **not confirmed** (Q4): the receipt says "City staff will confirm the department". Never ask the user to touch dumped items |
| `other` | Something else | City Hall general line | Saved with "department to be decided by City staff" |

Each category in the file has: `id`, `label`, `department`, `department_phone`, `ai_hint` (what it looks like, for the vision
prompt), `questions` (extra optional questions, e.g. "About how big is it?"), `keywords` (for typed reports),
`source_url`, `verified_on`. More categories are student stories (CITY-121 to CITY-125).

### 4.3 Safety gate (runs first, rule-based)

Keywords and patterns live in `data/city/fix_safety.json` (never in Python), e.g. sinkhole, water gushing, flooding road,
traffic light out, tree blocking road, car crash, downed power line, fire, someone hurt. A match:

- shows the emergency panel (red, same component as SMUD): **911 first**, then the Public Works 24-hour line;
  downed power lines also show SMUD's emergency number and a link to the SMUD Report an issue page;
- hides the chat input; **no case is written**; only **Start over** leaves it.

### 4.4 Acceptance criteria — trainer stories

#### CITY-101 RanchoFix page and greeting (3 pts)
- AC1 Page `app/views/city_fix.py` in the Rancho Cordova section, title "Report a street problem", `accent-city` header.
- AC2 Greeting offers chips: "Pothole", "Sidewalk", "Graffiti", "Illegal dumping", "Something else"; `photo_input` sits above the chat.
- AC3 Chat state under module key `city_fix`; Start over clears it and the photo.

#### CITY-102 Photo to category and description (5 pts)
- AC1 A photo passes image prep and the content check, then `classify_image` with the category labels and `ai_hint`s.
- AC2 Confident result: "This looks like a **pothole**. Is that right?" with chips Yes / Choose another.
- AC3 Unsure, `unknown` or a photo that is not a street problem (pets, selfies, food): the assistant asks the user to choose a category; it never guesses.
- AC4 The AI's description is 1 to 3 plain sentences, describes only what is visible, and never includes people, faces or license plates.
- AC5 The department always comes from `fix_categories.json`, never from the AI reply.

#### CITY-103 RanchoFix safety gate (3 pts)
- AC1 Every typed message and every photo description goes through the safety gate before any other step.
- AC2 Emergency panel as in §4.3; status `emergency`; no file written; tests prove it for each keyword group.
- AC3 Works without an OpenAI key (rule-based).

#### CITY-104 Location and details (5 pts)
- AC1 Asks for the location in one question: "Where is it? An address or the nearest cross streets, plus the ZIP." A one-line answer fills both.
- AC2 City area check (§3.2) on the ZIP: inside → continue; "may be outside" → note and continue; outside → soft message with County / Sacramento 311 info, no submit.
- AC3 Optional steps with Skip chips: category questions, name, phone or email ("so the City could follow up").
- AC4 No field is asked twice after an answer or skip.

#### CITY-105 Review and edit (3 pts)
- AC1 Review card: category, department, description, location, contact (or "No contact"), photo thumbnail.
- AC2 Chips: "Submit request", "Edit description", "Start over". Editing replaces the description with the user's text.
- AC3 Nothing is saved before "Submit request".

#### CITY-106 Save and demo receipt (3 pts)
- AC1 `city_cases.submit_request()` re-checks safety and City area, then writes `city_<RCC-id>.json` with: id, saved_at, feature `fix`, category, department, description, location, ZIP, area result, contact, `photo_attached: true|false` (the photo itself is **not** saved), `sent_to_city: false`.
- AC2 Receipt card shows the demo reference number, department, the §3.4 receipt disclaimer and a link to Rancho Cordova Connect.
- AC3 Unit tests: ID format, file contents, no file on emergency, no file when outside the City.

---

## 5. Feature: RanchoGreen AI (Recycling helper) — base app, trainer

### 5.1 Carts and options — `data/city/waste_guide.json`

Source: the hauler's **Atlas Disposal 2026 Residential Guide** (City residential hauler since Jan 1, 2025) and
Sacramento County household hazardous waste pages.

| `bin` | Label shown | Where it goes |
|---|---|---|
| `recycling` | Recycling (blue cart) | Empty, clean, dry and loose (not bagged); every other week |
| `organics` | Organics (green cart) | Food scraps, food-soiled paper, yard waste; weekly |
| `garbage` | Trash cart (color not named in the 2026 guide) | What is left that is not hazardous or electronic; weekly |
| `ewaste` | Electronic waste | Never in a cart (illegal). Free bulky item pickup (3 per year, book first) or a drop-off site |
| `hazardous` | Hazardous waste | Never in a cart. Drop-off sites (NARS, Kiefer Landfill) or the free curbside programs for batteries and motor oil; sharps by appointment |

The file holds: the five bins (label, cart color, rules, "yes" and "no" examples); an `items` list (name, aliases, `bin`,
tip, `safety` flag); `dropoff_sites` (name, address, phone, hours, what they accept, `source_url`); curbside programs; and
`last_updated`. Base app ships about 40 items; more are student stories (CITY-221 onward).

### 5.2 Flow

```
Photo or typed item ─► content check ─► safety items check
   ─► typed: match items list (name + aliases) ─► found: answer from data
   ─► photo, or typed with no match: AI picks one of the 5 bins + short item name ─► answer card ─► "Was this helpful?" chips
```

### 5.3 Acceptance criteria — trainer stories

#### CITY-201 RanchoGreen page and typed items (3 pts)
- AC1 Page `app/views/city_green.py`, title "Recycling helper"; greeting chips "Pizza box", "Battery", "Old phone", "Plastic bag".
- AC2 A typed item that matches `items` (case-insensitive, aliases included) answers **only** from the data; no AI call.
- AC3 Unknown typed items go to the AI step (CITY-202).

#### CITY-202 Photo or unknown item to bin (5 pts)
- AC1 Photo → image prep → content check → `classify_image` with the five bin labels; the result also names the item in a few words.
- AC2 The bin is validated against the five bins; unsure or `unknown` → the five bins as chips ("Which one do you think?") plus "I'm not sure" (shows the bin guide).
- AC3 If the AI's item name matches an item in the data, the **data's** bin wins over the AI's bin.

#### CITY-203 Answer card (3 pts)
- AC1 Card: item, bin with cart color shown in words **and** an icon (never color alone), one-line tip, what to do if dirty or broken.
- AC2 E-waste and hazardous answers list the matching drop-off sites (name, address, hours, phone link) and curbside programs from the data.
- AC3 "Data last updated" caption from `waste_guide.json`.

#### CITY-204 Hazardous and safety items (3 pts)
- AC1 Items flagged `safety` (needles and sharps, propane, batteries, broken glass, chemicals, ammunition or fireworks) show a safety note first: "Don't put this in any cart." For sharps, broken glass, ammunition or fireworks: "Don't touch it. Ask an adult to help." If something is smoking, leaking or on fire: call 911.
- AC2 Lithium batteries: "Tape both ends. Never in the trash or recycling (fire risk)."
- AC3 Rule-based, works without an OpenAI key; tests for each safety item.

---

## 6. Feature: RanchoPermit AI (Permit helper) — student feature

Built by students (CITY-301 to CITY-324). The trainer provides the data and keeps it fresh with the refresh tool (doc 06).

### 6.1 Behavior

1. The resident describes the project ("I want to add a patio cover", "convert my garage").
2. The app finds the **project** in `data/city/permits.json` (keywords and aliases first, AI only to choose among the listed projects).
3. If the answer depends on details (for example size over 120 sq ft), it asks the project's **questions** from the data, one at a time with chips.
4. It answers from the data: **Permit likely required / Likely no permit / Depends, check with the City**, the permit name, how to apply
   (online in **Rancho Cordova Online**), forms and handouts, typical documents.
5. It builds a **personal checklist** the user can tick and download.
6. It always ends with the confirm line (§3.4) and Permit Services contact. It **never** says "you don't need a permit" as a fact,
   never says a permit is approved, never quotes fees (the City gives estimates by email).

### 6.2 Data — `data/city/permits.json`

Per project: `id`, `name`, `aliases`, `summary` (hand-written, plain words), `permit_required` (`yes` | `no` | `depends`),
`exempt_when` (text, e.g. "under 120 sq ft"), `questions` (each with chips and the answer that changes the result),
`permit_type` (e.g. "Residential Misc. Electrical/Mechanical/Plumbing"), `apply_how`, `documents` (list), `forms` (name + URL),
`notes`, `rule_source` (`city` or `california_code`), `source_url`, `verified_on`.
Shared block: Permit Services contact, Rancho Cordova Online link, "Do I need a permit?" chart link, FAQ link.

**Base set (trainer, filled by the refresh tool):** patio cover, shed or accessory structure, fence or wall, water heater,
HVAC replacement, re-roof, rooftop solar, ADU / JADU.
**Added by students:** EV charger, electrical panel, pool or spa, demolition, garage conversion, window replacement, driveway or encroachment.

Fields marked by the refresh tool (official facts) are refreshed when the tool runs; hand-written fields (`summary`,
`questions`, `aliases`) are never overwritten (doc 06).

---

## 7. Feature: RanchoGrant AI (Grant navigator) — student feature

Built by students (CITY-401 to CITY-410). The trainer provides `data/city/grants.json` (Phase 0).

### 7.1 Behavior

1. **Discover:** asks about the organization (type, serves Rancho Cordova, project purpose, rough amount) and lists matching programs.
2. **Preliminary eligibility (rule-based):** "Likely eligible", "Likely not eligible" or "Check with City staff", each with plain reasons
   from the data. The AI never decides eligibility.
3. **Requirements and checklist:** documents and steps from the data (for CEIF: apply online in Submittable, project budget PDF
   showing CEIF use and any matching funds), downloadable.
4. **Deadlines and reporting:** cycle dates from the data with days left; if the stored cycle has passed: "The last cycle closed on
   … CEIF usually opens in early February. Check the City page for the next one." Plus the "Data last refreshed" tooltip (§3.3).
   After-award reporting (for CEIF: narrative Outcomes Reports and financial Use of Funds Reports at least twice during the grant
   period; details in the Standard Reporting Requirements document).
5. **Draft proposal:** an outline and draft text from the user's answers, grounded in the program's categories, labeled
   "Draft, review before submitting", downloadable as Markdown.

### 7.2 Data — `data/city/grants.json`

Per program: `id`, `name`, `summary`, `who_can_apply`, `exclusions`, `categories`, `amount_max` and notes, `cycle`
(`opens`, `closes`, `status_note`), `apply_how`, `portal_url`, `documents`, `reporting`, `contact`, `source_url`, `verified_on`.
Programs (from the City pages saved on 2026-11-27):

| Program | Who | Amount | Cycle | Apply |
|---|---|---|---|---|
| **CEIF** | Individuals, organizations, businesses, community partners | No maximum stated | FY 2026/27: Feb 9 – Mar 13, 2026 (school or park sites: Mar 6); opens each February | Online (Submittable) |
| **Community Micro Grant** | 501(c)(3)s, Rancho Cordova community groups, service organizations | Two $5,000 or one $10,000 per fiscal year, reimbursable | Rolling; reviewed within 30 days | Email application + 3 letters of support |
| **CDBG** | Organizations with HUD-eligible programs or projects | City received $675,050 in 2026 | Yearly (2027 application open) | Download application |

Past cycles must show as closed.

---

## 8. Data sources and integrations

| Source | Used for | Notes |
|---|---|---|
| cityofranchocordova.org: Building and Safety, Forms and Resources, FAQ, "Do I Need a Permit?" chart (PDF), ADU FAQ (PDF) | `permits.json` | Site blocks automated tools (HTTP 403 from its CDN). Refresh works from pages saved in a browser (doc 06) |
| cityofranchocordova.org: CEIF, Community Micro Grant, CDBG pages; cityofranchocordova.submittable.com | `grants.json` | Hand-maintained; check each cycle |
| cityofranchocordova.org: Public Works, Code Enforcement, Contact Us; Rancho Cordova Connect | `fix_categories.json`, `city_contacts.json` | Rancho Cordova Connect is linked only; never called |
| atlasdisposal.com 2026 Residential Guide (PDF) and resources page | `waste_guide.json` | robots.txt allows crawling with a 10 s delay; PDF links change yearly |
| wmr.saccounty.gov (HHW drop-off, NARS, Kiefer) | `waste_guide.json` drop-off sites | URLs move; link check in doc 06 |
| OpenAI chat (vision) and moderation | Photo classification, drafts, content check | Same key as SMUD |

The app itself calls **only OpenAI** for City features. City websites are read only by the trainer's refresh tool.
`data/README.md` gets a `city/` section listing each file, its source and its change log.

## 9. Screens (added to doc 02 §8)

| Screen | Page | Key states |
|---|---|---|
| S9 RanchoFix | Report a street problem | greeting · photo read (confirm category) · choose category · collecting · review card · receipt · emergency · outside City · photo refused |
| S10 RanchoGreen | Recycling helper | greeting · answer card · choose bin · safety note first · drop-off list |
| S11 RanchoPermit | Permit helper | greeting · question with chips · answer card · checklist (checkboxes + download) · project not listed (contact card) |
| S12 RanchoGrant | Grant navigator | greeting · eligibility questions · result card · checklist · deadlines card · draft editor + download |

Until a student feature is built its page shows the coming-soon panel (doc 02 S7). Home shows four City cards
(built pages active, others "Coming soon").

## 10. Out of scope

- Sending anything to Rancho Cordova Connect, Rancho Cordova Online, Submittable or any City system; real reference numbers.
- Saving photos; reading photo GPS; maps or address lookups from a map service.
- Fees, approvals, plan review, legal or zoning advice; deciding grant awards.
- Sign-in, database, or tracking real request status.
- Bypassing the City website's bot blocking in any way (doc 06).

## 11. Open questions

| # | Question | Default if not answered |
|---|---|---|
| Q4 | Which department handles illegal dumping reports (Public Works or Code Enforcement)? | **Still unknown** (trainer not sure). Code Enforcement in the data with `department_to_verify: true`; receipt says City staff will confirm |
| Q5 | Exact City limits by ZIP (95655, 95827, 95830 are shared with the County or the City of Sacramento) | "May be outside City limits" message for those ZIPs |
| Q6 | Next CEIF cycle dates (FY27/28) | **Decided:** don't track them. Show FY26/27 as closed, say it usually opens in early February, and show the "Data last refreshed" tooltip |
| Q7 | Can residents of the City use the County NARS household hazardous waste site? (The hauler's guide implies yes) | List it with "check eligibility with the site" |
| Q8 | Who fixes streetlights in the City? | **Answered:** City Public Works (poles have a 5-digit number; report through Rancho Cordova Connect). Only downed power lines go to SMUD |
| Q9 | Does the City allow automated access to its website for the refresh tool? | No; refresh uses pages saved in a browser (doc 06) |
| Q10 | Is there a public API for this data? | **Answered:** no API for permits, grants or waste rules (web pages and PDFs only). Sacramento County GIS publishes a public City Boundaries layer that could replace the ZIP guess later (needs address-to-coordinates lookup; possible future story) |

`data/city/` was built on 2026-11-27 from pages the trainer saved in a browser; remaining gaps are listed in `data/README.md` → "Known gaps".
