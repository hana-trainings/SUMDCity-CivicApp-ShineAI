# Rancho Cordova: Work Planner

| | |
|---|---|
| **Branch** | `features/rancho-app` (base app work); students branch from it as `story/CITY-xxx-short-name` |
| **Requirements** | [04 City Features](../requirements/04-city-features.md) · [06 City Data Refresh Tool](../requirements/06-city-data-refresh-tool.md) · [02 UI/UX](../requirements/02-ui-ux-requirements.md) · [03 Non-functional](../requirements/03-non-functional-requirements.md) |
| **Student stories** | [rancho-student-stories.md](rancho-student-stories.md) (acceptance criteria + AI prompt for every story) |
| **Updated** | 2026-11-27 |

## 1. Who builds what

| Owner | Scope | Stories | Points |
|---|---|---|---|
| **Trainer** | Base app: shared City pieces, **RanchoGreen**, **RanchoFix**, City seed data | CITY-001 to 007, CITY-101 to 106, CITY-201 to 204 | 60 |
| **Trainer** | **Permit data refresh tool** (the "scraper": running it refreshes `permits.json`) | CITY-701 to 704 (+ CITY-705 waste, optional) | 16 (+5) |
| **Students** | **RanchoPermit** feature | CITY-301 to 310 | 34 |
| **Students** | More permit projects | CITY-321 to 324 | 12 |
| **Students** | **RanchoGrant** feature | CITY-401 to 410 | 36 |
| **Students** | Extra waste items and tools | CITY-221 to 225 | 17 |
| **Students** | More RanchoFix categories | CITY-121 to 125 | 17 |

Points: 2 = about 1–2 hours, 3 = about 2 hours, 5 = about 4 hours (with AI help). Student stories are always 3 or 5.

## 2. Phases

```
Phase 0  Trainer: shared City pieces + seed data ──┐
Phase 1  Trainer: RanchoGreen, then RanchoFix ──────┼──► Phase 3  Students: Permit, Grant, extensions ──► Phase 4  Demo day
Phase 2  Trainer: permit refresh tool (fills permits.json) ──┘
```

Students can start **RanchoGrant** (needs Phase 0 only) while the trainer finishes Phases 1 and 2.
**RanchoPermit** data stories need Phase 2's first refresh run; the permit page stories (301–303) need only Phase 0.

### Phase 0: shared City pieces (trainer) — 24 pts

| Order | Story | Pts | Done when |
|---|---|---|---|
| 1 | CITY-006 City seed data v1 (all `data/city/` files from browser-saved City pages) | 5 | **Done 2026-11-27**: 7 files, `tests/unit/test_city_seed_data.py`, `data/README.md` → `city/` with known gaps |
| 2 | CITY-001 City navigation and Home cards | 3 | Four City pages in the sidebar (coming soon where not built) |
| 3 | CITY-007 City disclaimers | 2 | City chat line shows on City pages |
| 4 | CITY-002 City area check | 3 | `inside` / `maybe` / `outside` tests pass |
| 5 | CITY-005 City demo cases (`RCC-` IDs) | 3 | Saved file has `sent_to_city: false`; ignored by git |
| 6 | CITY-003 Photo input, image prep, vision helper | 5 | GPS removed; labels validated; `pillow` pinned |
| 7 | CITY-004 Content check (moderation) | 3 | Flagged text and photos refused; tests mocked |

**Data built for CITY-006** (2026-11-27, from pages the trainer saved in a browser; open gaps in `data/README.md` → "Known gaps"):

| File | Must contain | Where to check |
|---|---|---|
| `city_area.json` | ZIPs 95670, 95742 (inside); 95655, 95827, 95830 (maybe) | City limits map (doc 04 Q5) |
| `city_contacts.json` | City Hall 916-851-8700; Public Works incl. after hours 916-851-8710; Permit Services 916-851-8760, PermitServices@CityofRanchoCordova.org; CEIF 916-851-8781, CEIFGrants@cityofranchocordova.org; Atlas Disposal 916-288-2800; NARS and Kiefer HHW sites | City Contact Us, Public Works, Building and Safety, CEIF pages; atlasdisposal.com; wmr.saccounty.gov |
| `fix_categories.json`, `fix_safety.json` | Base 5 categories (doc 04 §4.2), safety phrases (§4.3) | Public Works and Code Enforcement pages; Rancho Cordova Connect |
| `waste_guide.json` | 5 bins, ~40 items, drop-off sites, curbside programs | Atlas Disposal 2026 Residential Guide; County HHW pages |
| `grants.json` | CEIF, Community Micro Grant, CDBG public services (doc 04 §7.2) | CEIF, Micro Grant, CDBG pages; Submittable |
| `permits.json` | 8 base projects with hand-written fields (`summary`, `aliases`, `questions`, `chart_label`, `forms_label`); official fields filled by the Phase 2 refresh run | "Do I Need a Permit?" chart, Forms and Resources page |

### Phase 1: RanchoGreen then RanchoFix (trainer) — 36 pts

| Order | Story | Pts |
|---|---|---|
| 1 | CITY-201 Recycling helper page and typed items | 3 |
| 2 | CITY-204 Hazardous and safety items (rule-based, before any AI) | 3 |
| 3 | CITY-202 Photo or unknown item to bin | 5 |
| 4 | CITY-203 Answer card with drop-off sites | 3 |
| 5 | CITY-101 Report a street problem page and greeting | 3 |
| 6 | CITY-103 RanchoFix safety gate (before any intake) | 3 |
| 7 | CITY-102 Photo to category and description | 5 |
| 8 | CITY-104 Location and details | 5 |
| 9 | CITY-105 Review and edit | 3 |
| 10 | CITY-106 Save and demo receipt | 3 |

RanchoGreen comes first: it is the simplest photo feature and becomes the worked example students copy. As with SMUD, the
safety step is built before the intake that it protects.

### Phase 2: permit data refresh tool (trainer) — 16 pts (+5 optional)

Spec: doc 06. **Running the tool refreshes the data**; `--preview` only shows changes. The City website blocks automated tools,
so the tool reads pages you save in your browser into `scripts/city_sources/permits/` when a live request is blocked. It never
tries to get around the block.

| Order | Story | Pts | Done when |
|---|---|---|---|
| 1 | CITY-701 Fetch with saved-page fallback | 3 | Blocked pages listed under "Save this page"; `--saved-only` makes no requests |
| 2 | CITY-702 Parse permit chart and forms page | 5 | Fixture tests return the right values per project |
| 3 | CITY-703 Compare, validate, write, report | 5 | First real run fills the 8 base projects; `yes → no` changes blocked |
| 4 | CITY-704 Contacts and link check | 3 | Report lists broken and bot-blocked links separately |
| later | CITY-705 Waste guide refresh (optional) | 5 | Same rules for `waste_guide.json` |

**When to run it:** before students start RanchoPermit data stories, before each cohort and before demo day.
**How:** `python scripts/refresh_city_data.py` → read the report → save any pages it asks for → run again → review `git diff data/city/` → commit.
SMUD-701 (doc 05) works the same way and can be built after CITY-703, reusing its write and change-log helpers.

### Phase 3: student stories — 116 pts

Suggested teams (4–5 students each); each team owns one area so pull requests touch different files:

| Team | Area | Stories | Pts | Can start after |
|---|---|---|---|---|
| **A: Permit helper** | RanchoPermit chat | CITY-301 → 302 → 303 → 305 → 306 → 307 → 308, then 304, 309, 310 | 34 | Phase 0 (301–303); first refresh run for real answers |
| **B: Permit data** | More permit projects, then help Team A | CITY-321, 322, 323, 324 | 12 | CITY-302 merged |
| **C: Grant navigator** | RanchoGrant | CITY-401 → 402 → 403 → 404 → 406 → 407 → 410, then 405, 408 → 409 | 36 | Phase 0 |
| **D: Green + Fix extensions** | Waste items and Fix categories | CITY-221, 222, 223, 224, 225; CITY-121, 122, 123, 124, 125 | 34 | Phase 1 |

Rough pace: one student finishes 2–3 stories a week (2–4 hours each). With 16–20 students the 34 stories fit in about **2 weeks**.

Rules for students (also in each story's prompt): one story per branch and PR; paste the story's prompt; check every AC;
`ruff check .` and `python -m pytest tests/unit -q` green; never push to `main`; never merge your own PR.

### Phase 4: demo day

- [ ] Trainer runs the permit refresh tool and commits the refreshed data.
- [ ] Run every City demo by hand: pothole photo → receipt; pizza box photo; battery (safety note); patio cover over 120 sq ft → checklist; CEIF eligibility for a nonprofit youth project → checklist → draft.
- [ ] Emergency checks: "a tree is blocking the road" and "a car hit the traffic light" show the emergency panel and save nothing.
- [ ] Every City page shows the City disclaimer; every receipt says the demo number is not real.
- [ ] All tests pass in CI on the merged branch.

## 3. Tracking board

Copy into GitHub Projects or a spreadsheet. Status: To do · In progress · In review · Done.

| ID | Story | Owner | Pts | Phase | Status |
|---|---|---|---|---|---|
| CITY-006 | City seed data v1 | Trainer | 5 | 0 | Done |
| CITY-001 | City navigation and Home cards | Trainer | 3 | 0 | To do |
| CITY-007 | City disclaimers | Trainer | 2 | 0 | To do |
| CITY-002 | City area check | Trainer | 3 | 0 | To do |
| CITY-005 | City demo cases | Trainer | 3 | 0 | To do |
| CITY-003 | Photo input, image prep, vision helper | Trainer | 5 | 0 | To do |
| CITY-004 | Content check | Trainer | 3 | 0 | To do |
| CITY-201 | Recycling helper page and typed items | Trainer | 3 | 1 | To do |
| CITY-204 | Hazardous and safety items | Trainer | 3 | 1 | To do |
| CITY-202 | Photo or unknown item to bin | Trainer | 5 | 1 | To do |
| CITY-203 | Answer card with drop-off sites | Trainer | 3 | 1 | To do |
| CITY-101 | RanchoFix page and greeting | Trainer | 3 | 1 | To do |
| CITY-103 | RanchoFix safety gate | Trainer | 3 | 1 | To do |
| CITY-102 | Photo to category and description | Trainer | 5 | 1 | To do |
| CITY-104 | Location and details | Trainer | 5 | 1 | To do |
| CITY-105 | Review and edit | Trainer | 3 | 1 | To do |
| CITY-106 | Save and demo receipt | Trainer | 3 | 1 | To do |
| CITY-701 | Refresh: fetch with saved-page fallback | Trainer | 3 | 2 | To do |
| CITY-702 | Refresh: parse permit chart and forms | Trainer | 5 | 2 | To do |
| CITY-703 | Refresh: compare, validate, write, report | Trainer | 5 | 2 | To do |
| CITY-704 | Refresh: contacts and link check | Trainer | 3 | 2 | To do |
| CITY-705 | Refresh: waste guide (optional) | Trainer | 5 | 2 | To do |
| CITY-301 – 310 | RanchoPermit (10 stories) | Team A | 34 | 3 | To do |
| CITY-321 – 324 | More permit projects (4 stories) | Team B | 12 | 3 | To do |
| CITY-401 – 410 | RanchoGrant (10 stories) | Team C | 36 | 3 | To do |
| CITY-221 – 225 | Waste extensions (5 stories) | Team D | 17 | 3 | To do |
| CITY-121 – 125 | Fix categories (5 stories) | Team D | 17 | 3 | To do |

## 4. Risks and how we handle them

| Risk | Plan |
|---|---|
| City website blocks automated tools (seen 2026-11-27) | Refresh tool reads browser-saved pages; never bypasses the block (doc 06 §2) |
| Facts go stale (grant cycles, hours, phone numbers) | `verified_on` on every entry; "Data last updated" on pages; refresh before each cohort; past grant cycles shown as past |
| AI says something wrong about permits or grants | The AI only explains data; Python decides results; guard stories CITY-308 and CITY-410 |
| Inappropriate photos or text from users (minors in class) | Moderation check before any AI call (CITY-004); polite refusal; nothing saved |
| Privacy in photos (faces, plates, GPS) | Metadata stripped, photos never saved, prompts forbid describing people or plates |
| Students' PRs clash in shared files | Teams own separate folders; shared changes (`streamlit_app.py`, components, `llm.py`) need trainer approval |
| Open questions Q4–Q9 (doc 04 §11) | Defaults are written down; the trainer confirms during CITY-006 |
