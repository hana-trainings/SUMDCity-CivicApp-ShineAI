# Rancho Cordova: Student Stories

| | |
|---|---|
| **For** | Cohort students building City features on top of the base app |
| **Feature rules** | [docs/requirements/04-city-features.md](../requirements/04-city-features.md) (read the section for your feature first) |
| **Schedule and assignments** | [rancho-work-planner.md](rancho-work-planner.md) |
| **Size** | Every story is **3 or 5 points** = about **2 to 4 hours** with an AI assistant (3 pts ≈ 2 h, 5 pts ≈ 4 h) |

## How to work a story

1. **Pick** a story whose "Needs" are merged. Create a branch: `git switch -c story/CITY-303-permit-matching`.
2. **Paste the prompt** for your story into Claude Code (or your AI assistant) from the repo folder. Read the plan it shows you
   and say yes or correct it **before** it writes code.
3. **Check every acceptance criterion (AC)** yourself in the running app: `streamlit run app/streamlit_app.py`.
4. `ruff check .` and `python -m pytest tests/unit -q` must pass.
5. Commit with your story ID (`CITY-303: match permit projects by keyword`), push your branch, open a pull request, ask for review.
   Never push to `main` and never merge your own PR.

### Definition of done (every story)

- [ ] Every AC passes in the app and has a unit test where it is logic (services), not only looks.
- [ ] Layers respected: page (`app/views`) → service (`app/services/city/`) → data (`data/city/`). Pages have no rules, no file reading, no OpenAI calls, no CSS.
- [ ] Facts (permits, programs, items, phones, links) come from JSON in `data/city/`, never typed in Python.
- [ ] Looks like the rest of the app: shared components, `chat_panel`, doc 02 checklist (§12), works at phone width.
- [ ] Tests run offline (OpenAI is mocked with the `fake_llm` fixture in `tests/conftest.py`).
- [ ] All text and test data are suitable for all ages.
- [ ] Any JSON change updates `verified_on` / `last_updated` and adds a row to the `city/` change log in `data/README.md`.

### Prompt tips

- Keep the first line of every prompt: it makes the AI read the rules and your story before coding.
- If the AI wants to change files outside your story (for example `app/streamlit_app.py` or a shared component), stop and ask your trainer.
- If a test fails, ask the AI: "Is the test wrong or the code wrong? Explain before changing anything."
- Data stories: open the official page in **your browser** and copy facts yourself. The City website blocks automated tools, so
  don't ask the AI to scrape it, and don't let it invent phone numbers, links or dates.

---

## A. RanchoPermit AI: Permit helper (CITY-301 to CITY-310)

Feature rules: doc 04 §6. Data: `data/city/permits.json` (base 8 projects provided by the trainer).
Recommended order: 301 → 302 → 303 → 305 → 306 → 307 → 308, then 304, 309, 310 in any order.

### CITY-301 Permit helper page and greeting (3 pts)
**Needs:** base app Phase 0 (CITY-001).
**As a** resident **I want** a Permit helper page that greets me **so that** I know what I can ask.

- AC1 `app/views/city_permit.py` replaces the coming-soon page for "Permit helper" in the Rancho Cordova section (accent-city header, icon `assignment`).
- AC2 The assistant speaks first: one sentence on what it does, plus chips "Patio cover", "ADU", "Water heater", "Solar panels", "Something else".
- AC3 Chat state lives under module key `city_permit`; Start over clears it.
- AC4 `app/services/city/permit_chat.py` has `start()` and `respond(state, text)` (same contract as the SMUD chats). For now, any message gets "Thanks! Permit answers are coming soon."
- AC5 Page smoke test (AppTest) renders with and without an OpenAI key.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 6, and story CITY-301 in docs/planning/rancho-student-stories.md.
Then show me a short plan before writing code.
Build the Permit helper page (app/views/city_permit.py) and app/services/city/permit_chat.py with start() and respond(),
copying the pattern of app/views/smud_incentive_finder.py and app/services/smud/incentives_chat.py.
Use chat_panel from app/components/chat.py and the City disclaimer. No CSS in the page.
Add an AppTest smoke test in tests/unit/test_city_permit_page.py. Run ruff check . and python -m pytest tests/unit -q,
fix any failures, and summarize what you changed file by file.
```

### CITY-302 Permit data model and loader (3 pts)
**Needs:** CITY-006 (permits.json exists).
**As a** developer **I want** typed permit data **so that** the chat code never reads raw JSON.

- AC1 `app/models/city_permit.py` has Pydantic models `PermitProject`, `PermitQuestion`, `PermitForm`, `PermitCatalog` matching doc 04 §6.2.
- AC2 `app/services/city/permits.py` has `load_catalog()`, `get_project(project_id)` and `list_projects()`, loading through `seed_data.load_json("city/permits.json")`.
- AC3 `permit_required` only accepts `yes`, `no`, `depends`; an invalid file raises a clear error naming the project.
- AC4 Tests: every project in the real file loads; a broken sample fails with a helpful message.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 6.2, and story CITY-302 in docs/planning/rancho-student-stories.md.
Open data/city/permits.json and show me the models you plan to write before coding.
Create Pydantic models in app/models/city_permit.py and a loader service in app/services/city/permits.py
(use app/services/seed_data.load_json, like app/services/smud/incentives.py does).
Write tests in tests/unit/test_city_permit_data.py that load the real file and reject a bad value for permit_required.
Run ruff check . and python -m pytest tests/unit -q and fix failures. Do not change permits.json.
```

### CITY-303 Find the project from what the user types (3 pts)
**Needs:** CITY-301, CITY-302.
**As a** resident **I want** the helper to understand "I want to put a roof over my back patio" **so that** I get the right answer.

- AC1 `match_project(text)` in `permits.py` matches a project by its `name` and `aliases` (case-insensitive, whole words; "patio roof" → patio cover).
- AC2 Returns one project, several (then the chat shows them as chips: "Did you mean…?") or none.
- AC3 None → "I don't have that project yet." plus a chip list of all projects and "Something else".
- AC4 The chat uses the match result to move to the next step; no AI call in this story.
- AC5 Tests with at least 8 example sentences, including one that matches two projects.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 6.1, and story CITY-303 in docs/planning/rancho-student-stories.md.
Plan first: list the example sentences you will test and what each should match.
Add match_project(text) to app/services/city/permits.py using names and aliases from permits.json (no hard-coded project words),
and use it in app/services/city/permit_chat.py so chips appear for "several" and "none".
Do not call OpenAI. Add tests in tests/unit/test_city_permit_matching.py. Run ruff and pytest and fix failures.
```

### CITY-304 AI fallback to pick the project (3 pts)
**Needs:** CITY-303.
**As a** resident **I want** the helper to understand unusual wording **so that** I don't have to guess the right word.

- AC1 When `match_project` finds none, one LLM call (through `app/services/llm.py`) chooses from the list of project IDs or `unknown`.
- AC2 Any answer not in the list is treated as `unknown` (server-side validation wins).
- AC3 The assistant confirms before answering: "It sounds like a **garage conversion**. Is that right?" (Yes / Choose another).
- AC4 Without an OpenAI key, the step is skipped and the "none" path from CITY-303 is used.
- AC5 Tests mock the LLM: valid ID, invented ID, error.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/03-non-functional-requirements.md NFR-LLM-02 and NFR-CITY-01, and story CITY-304 in
docs/planning/rancho-student-stories.md. Show me the system prompt you plan to use before coding.
In app/services/city/permits.py add a function that asks the LLM (via app/services/llm.chat_json) to pick one project ID
from the IDs in permits.json, and validate the answer in Python. Wire it into permit_chat.py only when match_project finds nothing,
with a Yes / Choose another confirmation. Use the fake_llm fixture for tests in tests/unit/test_city_permit_ai_match.py.
Run ruff and pytest and fix failures.
```

### CITY-305 Follow-up questions that change the answer (5 pts)
**Needs:** CITY-303.
**As a** resident **I want** to be asked only what matters (like size) **so that** the answer fits my project.

- AC1 A project with `permit_required: depends` asks its `questions` from the data, one per turn, each with chips (e.g. "Is it bigger than 120 square feet?" Yes / No / Not sure).
- AC2 Each question's chips map to an outcome in the data (`yes`, `no`, `depends`); the final result is decided in Python from those answers.
- AC3 "Not sure" never leads to "no permit"; it leads to "Depends, check with the City".
- AC4 Projects with `yes` or `no` skip the questions.
- AC5 Tests: patio cover under 120 sq ft, over 120 sq ft, not sure.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 6, and story CITY-305 in docs/planning/rancho-student-stories.md.
Look at the "questions" in data/city/permits.json and explain how you will turn answers into a result before coding.
Add a pure function decide_permit(project, answers) in app/services/city/permits.py and a question step in permit_chat.py
(one question per turn, chips from the data, store answers in state.fields). "Not sure" must never produce "no permit".
Tests in tests/unit/test_city_permit_questions.py. Run ruff and pytest and fix failures.
```

### CITY-306 Permit answer card (3 pts)
**Needs:** CITY-305.
**As a** resident **I want** a clear answer card **so that** I know what to do next.

- AC1 Answer card (`answer_card` component) inside the assistant message: badge "Permit likely required" / "Likely no permit" / "Depends, check with the City" (icon + words), the project summary, permit type, how to apply in Rancho Cordova Online, forms as link buttons.
- AC2 `rule_source: california_code` adds "This is a general California rule; the City may differ."
- AC3 Every answer ends with the confirm line from doc 04 §3.4 and the Permit Services phone and email from `city_contacts.json`.
- AC4 No fees are shown, ever.
- AC5 Test that the result block contains the confirm line and no "$" amounts.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/02-ui-ux-requirements.md (section 5 "Answer card" and S11), docs/requirements/04-city-features.md
sections 3.4 and 6, and story CITY-306 in docs/planning/rancho-student-stories.md. Plan first.
Create app/components/city_permit.py that draws the answer card from a result model (use the shared answer_card if it exists;
otherwise ask me before creating a shared component). Contacts come from data/city/city_contacts.json via a service.
No CSS in pages. Add tests for the result content in tests/unit/test_city_permit_answer.py. Run ruff and pytest and fix failures.
```

### CITY-307 Personal checklist with download (3 pts)
**Needs:** CITY-306.
**As a** resident **I want** a checklist I can tick and download **so that** I can prepare my application.

- AC1 After the answer the assistant offers "Make my checklist".
- AC2 Checklist = project `documents` + steps from `apply_how` + any items added by the user's answers (e.g. a site plan when over 120 sq ft), built by a pure function.
- AC3 Shown with checkboxes (`checklist` component); ticks are remembered while on the page.
- AC4 Download button saves `permit-checklist-<project>.md` with title, date, items and the confirm line.
- AC5 Tests for the checklist builder and the Markdown text.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 6.1 step 5, docs/requirements/02-ui-ux-requirements.md
("Checklist" component), and story CITY-307 in docs/planning/rancho-student-stories.md. Plan first.
Add build_checklist(project, answers) and checklist_markdown(...) as pure functions in app/services/city/permits.py,
then show the list with checkboxes and an st.download_button. Tests in tests/unit/test_city_permit_checklist.py.
Run ruff and pytest and fix failures.
```

### CITY-308 No-guarantee guard for permit answers (3 pts)
**Needs:** CITY-306.
**As the** City **I want** the helper never to promise anything **so that** residents don't skip a required permit.

- AC1 Any AI-written permit text is checked by the approval-claim guard in `app/services/llm.py`, extended with permit phrases ("you don't need a permit", "no permit is needed", "approved", "guaranteed", "you can skip").
- AC2 A reply that fails the guard is replaced with a safe sentence from the data.
- AC3 The words "Likely" or "Depends" always appear in the badge; never "No permit needed" as a fact.
- AC4 Tests: five unsafe sentences are caught; five safe ones pass.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/03-non-functional-requirements.md NFR-CITY-03, app/services/llm.py (APPROVAL_CLAIMS and
makes_approval_claim), and story CITY-308 in docs/planning/rancho-student-stories.md. Plan first.
Extend the guard with permit phrases (keep the SMUD phrases working) and use it on any AI text shown by the Permit helper.
Add tests in tests/unit/test_city_permit_guard.py and make sure tests/unit/test_llm_claims.py still passes.
Run ruff and pytest and fix failures.
```

### CITY-309 Follow-up questions about the current project (5 pts)
**Needs:** CITY-306, CITY-308.
**As a** resident **I want** to ask "What documents do I need?" or "How long is it valid?" **so that** I get more detail without starting over.

- AC1 After an answer, free questions go to one LLM call that gets **only** the current project's data as facts.
- AC2 If the facts don't contain the answer, the reply says so and shows the Permit Services contact (no guessing).
- AC3 Replies pass the CITY-308 guard and end with the confirm line.
- AC4 Asking about a different project switches project (uses CITY-303 matching first).
- AC5 Tests with mocked LLM: answered from facts, not in facts, project switch.

**Prompt**
```text
Read CLAUDE.md, NFR-LLM-03 and NFR-CITY-03 in docs/requirements/03-non-functional-requirements.md, and story CITY-309 in
docs/planning/rancho-student-stories.md. Look at app/services/smud/incentives_live_chat.py for how we ground an LLM answer in
given facts. Show me your system prompt first.
Add a grounded follow-up step to permit_chat.py that sends only the current project's JSON as facts, runs the guard,
and falls back to the contact card. Tests with fake_llm in tests/unit/test_city_permit_followup.py. Run ruff and pytest.
```

### CITY-310 Project not listed: talk to Permit Services (3 pts)
**Needs:** CITY-303.
**As a** resident with an unusual project **I want** to know who to ask **so that** I'm not stuck.

- AC1 "Something else" or an unknown project shows a contact card: Permit Services phone (tap to call), email, address, City Hall hours, link to the "Do I need a permit?" chart and the FAQ.
- AC2 All values come from `city_contacts.json` and `permits.json` → shared links.
- AC3 The chat offers "Try another project" and "Start over".
- AC4 Test that the card has the phone as a `tel:` link and no hard-coded values.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md sections 3.2 and 6, and story CITY-310 in docs/planning/rancho-student-stories.md.
Plan first. Add a contact-card result for unknown projects using values from data/city/city_contacts.json and the shared links
in permits.json (no phone numbers or URLs in Python). Tests in tests/unit/test_city_permit_contact.py. Run ruff and pytest.
```

---

## B. More permit projects (CITY-321 to CITY-324)

Each story adds projects to `data/city/permits.json`. Facts must come from the City pages listed in doc 04 §8, opened in
**your browser**. Mark `rule_source` honestly (`city` or `california_code`). Add `chart_label` / `forms_label` so the trainer's
refresh tool (doc 06) can keep them up to date.

### CITY-321 Add EV charger and electrical panel upgrade (3 pts)
**Needs:** CITY-302.
- AC1 Two projects added with every field from doc 04 §6.2, including aliases ("car charger", "Level 2 charger", "service upgrade", "new breaker box").
- AC2 Forms point to the City's "Electric Vehicle Charger – Residential Permit" and the residential Misc. Electrical/Mechanical/Plumbing permit pages, copied from the Forms and Resources page.
- AC3 `source_url` and `verified_on` set; change log row added in `data/README.md`.
- AC4 Tests: both load; "I want a Tesla charger at home" matches EV charger; the checklist builds.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 6.2 and data/README.md, and story CITY-321 in
docs/planning/rancho-student-stories.md. I will paste the facts I copied from the City website in my browser:
[PASTE FACTS AND URLS HERE]
Using only those facts, add the EV charger and electrical panel projects to data/city/permits.json in the same shape as the existing
projects. Do not invent URLs, phone numbers or rules; leave a field empty and tell me if a fact is missing.
Add a change log row in data/README.md and tests in tests/unit/test_city_permit_projects.py. Run ruff and pytest.
```

### CITY-322 Add pool or spa and demolition (3 pts)
**Needs:** CITY-302.
- AC1 Two projects added; demolition includes the City's construction and demolition debris recycling note and its form number.
- AC2 Pool/spa notes that pool safety (barrier) rules apply, as a general California rule if the City page doesn't say more.
- AC3 Aliases include "hot tub", "jacuzzi", "tear down", "knock down".
- AC4 Data rules and tests as in CITY-321.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 6.2, and story CITY-322 in docs/planning/rancho-student-stories.md.
Here are the facts I copied from the City website in my browser: [PASTE FACTS AND URLS HERE]
Add pool/spa and demolition to data/city/permits.json using only these facts, same shape as existing projects.
Mark general state rules with rule_source "california_code". Add change log row and tests. Run ruff and pytest.
```

### CITY-323 Add garage conversion and window replacement (3 pts)
**Needs:** CITY-302, CITY-305.
- AC1 Garage conversion: `permit_required: yes`, a question "Will it become a separate home (ADU) or extra room?" that points to the ADU project when "ADU".
- AC2 Window replacement: `rule_source: california_code` (energy code), `permit_required: depends`, with the "general California rule" note.
- AC3 Aliases include "turn my garage into a room", "new windows".
- AC4 Data rules and tests, including the ADU hand-off.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 6.2, and story CITY-323 in docs/planning/rancho-student-stories.md.
Facts I copied from the City website and the ADU FAQ in my browser: [PASTE FACTS AND URLS HERE]
Add garage conversion and window replacement to data/city/permits.json. The garage question that answers "ADU" must point to the ADU
project (explain how the existing question format can do that, or ask me before changing the format). Tests and change log row.
Run ruff and pytest.
```

### CITY-324 Add driveway or work in the street (encroachment) (3 pts)
**Needs:** CITY-302.
- AC1 Project handled by **Public Works** (not Building and Safety): the answer card shows the Public Works contact from `city_contacts.json`.
- AC2 Explains in plain words that work in the sidewalk or street area needs an encroachment permit, with the municipal code link.
- AC3 Aliases include "widen my driveway", "curb cut", "dumpster in the street".
- AC4 Data rules and tests, including the department shown.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 6.2, and story CITY-324 in docs/planning/rancho-student-stories.md.
Facts I copied from the City and municipal code pages in my browser: [PASTE FACTS AND URLS HERE]
Add the driveway / encroachment project to data/city/permits.json with a "department" field that makes the answer card show
Public Works contacts (ask me before changing shared models). Tests and change log row. Run ruff and pytest.
```

---

## C. RanchoGrant AI: Grant navigator (CITY-401 to CITY-410)

Feature rules: doc 04 §7. Data: `data/city/grants.json` (CEIF, Community Micro Grant, CDBG public services; provided by the trainer).
Recommended order: 401 → 402 → 403 → 404 → 406 → 407 → 410, then 405, 408 → 409.

### CITY-401 Grant navigator page and greeting (3 pts)
**Needs:** base app Phase 0 (CITY-001).
- AC1 `app/views/city_grant.py` replaces the coming-soon page "Grant navigator" (icon `volunteer_activism`).
- AC2 Greeting: one sentence ("I help community groups explore City of Rancho Cordova funding.") plus chips "Find funding", "Am I eligible?", "Help me write a proposal".
- AC3 `app/services/city/grant_chat.py` with `start()` / `respond()`; module key `city_grant`.
- AC4 An "About CEIF" expander under the page header shows the program summary from `grants.json` (through a service).
- AC5 Page smoke test with and without an OpenAI key.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 7, and story CITY-401 in docs/planning/rancho-student-stories.md.
Plan first. Build app/views/city_grant.py and app/services/city/grant_chat.py (start/respond) following the pattern of the
SMUD incentive finder files. The About CEIF text must come from data/city/grants.json through a service function.
AppTest smoke test in tests/unit/test_city_grant_page.py. Run ruff and pytest and fix failures.
```

### CITY-402 Grant data model and loader (3 pts)
**Needs:** CITY-006.
- AC1 Pydantic models in `app/models/city_grant.py` for programs, cycle, contact, reporting (doc 04 §7.2).
- AC2 `app/services/city/grants.py`: `load_programs()`, `get_program(id)`; dates parsed as `date`.
- AC3 `cycle_status(program, today)` returns `open`, `upcoming`, `closed` or `unknown` (pure function; `today` passed in for tests).
- AC4 Tests: all programs load; each cycle status with fixed dates.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 7.2, and story CITY-402 in docs/planning/rancho-student-stories.md.
Open data/city/grants.json and show me the models first. Create app/models/city_grant.py and app/services/city/grants.py
(load through seed_data.load_json). cycle_status must take "today" as a parameter so tests don't depend on the real date.
Tests in tests/unit/test_city_grant_data.py. Run ruff and pytest.
```

### CITY-403 Eligibility questions (5 pts)
**Needs:** CITY-401, CITY-402.
- AC1 The chat asks, one per turn with chips: organization type (Nonprofit 501(c)(3), Community group or club, Service organization, School group, Business, Individual), does the project benefit Rancho Cordova (Yes / Partly / No), purpose (CEIF `criteria` from `grants.json`), is it a one-time event free and open to the public (Yes / No), rough amount (Up to $5,000, $5,000–$10,000, Over $10,000).
- AC2 Chip lists come from the data, not Python.
- AC3 A one-line answer that covers several questions fills them all (simple keyword rules; no AI needed).
- AC4 Answers are stored in `state.fields`; Start over clears them; no question asked twice.
- AC5 Tests for the full chip path and for one sentence that fills two answers.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 7.1, docs/requirements/02-ui-ux-requirements.md section 7,
and story CITY-403 in docs/planning/rancho-student-stories.md. Plan the question steps first.
Add the eligibility question flow to app/services/city/grant_chat.py: one question per turn, chips from data/city/grants.json,
answers in state.fields, never ask twice. Tests in tests/unit/test_city_grant_questions.py. Run ruff and pytest.
```

### CITY-404 Preliminary eligibility rules (5 pts)
**Needs:** CITY-403.
- AC1 Pure function `check_eligibility(program, answers)` returns `likely_eligible`, `likely_not_eligible` or `check_with_staff` plus a list of plain reasons.
- AC2 Rules come from the program data: `who_can_apply`, `exclusions` (e.g. political activities, no public purpose), `must_benefit_rancho_cordova`, `must_be_free_and_open`, `amount_max` (Micro Grant $10,000; CEIF has no stated maximum, so amount never makes CEIF "not eligible").
- AC3 "Partly" benefits Rancho Cordova, or an amount above a program's `amount_max` → `check_with_staff` or a pointer to a better-fitting program, never a hard no from the amount alone.
- AC4 Result card with badge (icon + words), reasons, and the confirm line. The AI is never asked to decide.
- AC5 Tests: at least 6 cases covering every result.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 7, NFR-CITY-01 and NFR-CITY-03 in doc 03, and story CITY-404 in
docs/planning/rancho-student-stories.md. Show me the rules table you will implement (from grants.json) before coding.
Write check_eligibility(program, answers) as a pure function in app/services/city/grants.py (no LLM) and show its result as a card.
Tests in tests/unit/test_city_grant_eligibility.py with at least 6 cases. Run ruff and pytest.
```

### CITY-405 Find matching programs (3 pts)
**Needs:** CITY-404.
- AC1 "Find funding" runs `check_eligibility` for every program and lists them best first (likely eligible, check with staff, then not eligible collapsed in an expander).
- AC2 Each program row: name, one-line summary, amount note, cycle status, official link button.
- AC3 CDBG shows "For programs that mainly serve low- and moderate-income residents".
- AC4 Tests for the ordering.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 7.1 step 1, and story CITY-405 in docs/planning/rancho-student-stories.md.
Plan first. Add rank_programs(answers) to app/services/city/grants.py using check_eligibility, and a program list component in
app/components/city_grant.py. Tests in tests/unit/test_city_grant_matching.py. Run ruff and pytest.
```

### CITY-406 Application checklist with download (3 pts)
**Needs:** CITY-404.
- AC1 For the chosen program: documents and steps from the data (CEIF: apply online in Submittable; project budget as a PDF showing how CEIF money is used and any matching or in-kind funds).
- AC2 Checkbox list (`checklist` component) and download `grant-checklist-<program>.md` with contact email and phone.
- AC3 Pure builder function; tests for the list and the Markdown.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 7.1 step 3, and story CITY-406 in docs/planning/rancho-student-stories.md.
Plan first. Add build_grant_checklist(program) and its Markdown export in app/services/city/grants.py; show it with checkboxes
and st.download_button. Facts only from grants.json. Tests in tests/unit/test_city_grant_checklist.py. Run ruff and pytest.
```

### CITY-407 Deadlines and reporting card (3 pts)
**Needs:** CITY-402.
- AC1 Card shows cycle status: open (closes on date, "N days left"), upcoming (opens on date), closed ("The last cycle closed on Mar 13, 2026. CEIF usually opens in early February. Check the City page for the next one."), rolling (Micro Grant), unknown. CEIF also shows the earlier school/park deadline.
- AC2 Reporting after award, from the data (CEIF: Outcomes Reports and Use of Funds Reports at least twice during the grant period, with a link to the Standard Reporting Requirements; Micro Grant: reimbursement with receipts).
- AC3 "Data last refreshed" label with its tooltip (doc 04 §3.3); past cycles are never shown as open.
- AC4 Tests with fixed dates for each status, including the day the cycle closes.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 7.1 step 4, NFR-CITY-04 in doc 03, and story CITY-407 in
docs/planning/rancho-student-stories.md. Plan first. Use cycle_status from CITY-402; add days_left(program, today) and a deadlines
card. Pass "today" in so tests use fixed dates. Tests in tests/unit/test_city_grant_deadlines.py. Run ruff and pytest.
```

### CITY-408 Draft proposal writer (5 pts)
**Needs:** CITY-404.
- AC1 "Help me write a proposal" asks 4 short questions (project name, who it helps, what you'll do, how you'll spend the money), one per turn.
- AC2 One LLM call writes a draft with headings: Summary, Community need, Project plan, Budget overview, How we'll measure success, using only the user's answers and the program's categories.
- AC3 The draft never invents numbers, partners, dates or promises of funding; amounts appear only if the user gave them.
- AC4 Labeled "Draft, review before submitting"; passes the CITY-410 guard.
- AC5 Tests with mocked LLM check the prompt contains only allowed facts, and the label is present.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 7.1 step 5, NFR-LLM-03 and NFR-MOD-02 in doc 03, and story CITY-408
in docs/planning/rancho-student-stories.md. Show me the system prompt and the 4 questions first.
Add a draft step to grant_chat.py that collects the answers, calls app/services/llm.complete_text once, and shows the draft
with the "Draft" label. Tests with fake_llm in tests/unit/test_city_grant_draft.py. Run ruff and pytest.
```

### CITY-409 Edit and download the draft (3 pts)
**Needs:** CITY-408.
- AC1 The draft appears in an editable text area under the assistant message.
- AC2 Download button saves `proposal-draft-<program>.md` with the edited text plus the program name, contact and the confirm line.
- AC3 "Write it again" re-runs the draft with the same answers; "Shorter" asks for a version under 300 words.
- AC4 Tests for the Markdown export (including edited text).

**Prompt**
```text
Read CLAUDE.md, docs/requirements/02-ui-ux-requirements.md S12, and story CITY-409 in docs/planning/rancho-student-stories.md.
Plan first. Show the draft in st.text_area (keyed per module), add st.download_button for Markdown, and chips "Write it again"
and "Shorter". Keep the export as a pure function in app/services/city/grants.py with tests in
tests/unit/test_city_grant_draft_export.py. Run ruff and pytest.
```

### CITY-410 No-promise guard for grant answers (3 pts)
**Needs:** CITY-404.
- AC1 Any AI text in the Grant navigator is checked for promise phrases ("you will receive", "guaranteed", "approved", "you qualify for $…", "you are awarded").
- AC2 Failing text is replaced with a safe sentence; amounts and dates in AI text must exist in the data or the user's answers.
- AC3 Tests: five unsafe and five safe sentences; one invented dollar amount is caught.

**Prompt**
```text
Read CLAUDE.md, NFR-CITY-03 in docs/requirements/03-non-functional-requirements.md, app/services/llm.py (makes_approval_claim),
and story CITY-410 in docs/planning/rancho-student-stories.md. Plan first.
Extend the guard with grant phrases and add a check that every $ amount and date in AI text appears in the provided facts.
Use it everywhere the Grant navigator shows AI text. Tests in tests/unit/test_city_grant_guard.py; keep test_llm_claims.py green.
Run ruff and pytest.
```

---

## D. RanchoGreen: extra waste items and tools (CITY-221 to CITY-225)

Feature rules: doc 04 §5. Data: `data/city/waste_guide.json`. Source: the Atlas Disposal 2026 Residential Guide and the
Sacramento County household hazardous waste pages, opened in your browser.

### CITY-221 Add 20 more everyday items (3 pts)
**Needs:** base RanchoGreen (CITY-201 to 204).
- AC1 20 new items with `name`, `aliases`, `bin`, `tip`, `safety`, e.g. coffee cups, juice boxes, milk cartons, chip bags, aluminum foil, egg cartons, shredded paper, yogurt cups, takeout containers, toothpaste tubes, broken toys, clothes, garden hose, light bulbs, paint cans, printer ink, cooking oil, old medicine, a cracked phone screen, styrofoam.
- AC2 Each bin choice matches the guide; unclear items get a tip that explains why.
- AC3 No duplicates (a test checks names and aliases are unique across all items).
- AC4 Change log row; tests that 5 of the new items answer correctly from typed text.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 5, data/README.md, and story CITY-221 in
docs/planning/rancho-student-stories.md. Here is what I copied from the hauler's guide in my browser: [PASTE FACTS HERE]
Add 20 items to data/city/waste_guide.json using only these facts and the existing item shape. Tell me any item where the guide
is unclear instead of guessing. Add a uniqueness test and item tests in tests/unit/test_city_waste_items.py. Run ruff and pytest.
```

### CITY-222 Better item search: typos and plurals (3 pts)
**Needs:** CITY-201.
- AC1 Typed item search handles plurals ("batteries" → battery), simple typos ("pizzza box") and extra words ("an old greasy pizza box") using Python's `difflib`.
- AC2 Close but uncertain matches ask "Did you mean **pizza box**?" (Yes / No).
- AC3 No new packages.
- AC4 Tests with at least 10 inputs, including one that should not match anything.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 5.2, and story CITY-222 in docs/planning/rancho-student-stories.md.
Find the current item matching code in app/services/city/ and show me how you'll improve it with difflib (standard library only).
Add a "Did you mean...?" step for uncertain matches. Tests in tests/unit/test_city_waste_search.py. Run ruff and pytest.
```

### CITY-223 Drop-off places card with directions link (3 pts)
**Needs:** CITY-203.
- AC1 "Where can I take it?" chip after e-waste and hazardous answers shows each matching site: name, address, open days and hours, phone (`tel:` link), what it accepts, limits (e.g. 15 gallons or 125 lb per month at NARS).
- AC2 A "Directions" link button opens a maps search for the address (a plain link; no map API).
- AC3 Sites are filtered by what they accept (e.g. Kiefer only for antifreeze, batteries, oil, filters and paint).
- AC4 Tests for the filter.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 5, and story CITY-223 in docs/planning/rancho-student-stories.md.
Plan first. Add sites_for(bin_or_item) in the waste service (filter by "accepts" in data/city/waste_guide.json) and a drop-off card
component with a Directions link button (URL-encoded address, no API key). Tests in tests/unit/test_city_waste_dropoff.py.
Run ruff and pytest.
```

### CITY-224 Big items: bulky pickup helper (3 pts)
**Needs:** CITY-201.
- AC1 Items like couch, mattress (bagged), appliances, barbecue, tires, carpet get `bin: bulky` guidance: free bulky pickup (3 per year), book first with the hauler (phone and app from data), rules (out by 6 AM, not more than 24 hours early, pile no bigger than 10 cubic yards, 6 feet from cars).
- AC2 Items the pickup refuses (paint, batteries, propane, construction debris) point to the right place instead.
- AC3 All rules come from `waste_guide.json` (add a `bulky_pickup` block with `source_url`).
- AC4 Tests for one accepted and one refused item.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 5, and story CITY-224 in docs/planning/rancho-student-stories.md.
Facts I copied from page 10 of the hauler's 2026 Residential Guide (or its bulky item flyer) in my browser: [PASTE FACTS HERE]
Add a bulky_pickup block and bulky items to data/city/waste_guide.json, and show the bulky guidance card. Ask me before adding a
new bin value to the models. Tests in tests/unit/test_city_waste_bulky.py. Run ruff and pytest.
```

### CITY-225 Sorting quiz (5 pts)
**Needs:** CITY-221.
- AC1 A "Quiz me" chip starts 5 questions: an item name and the bins as chips.
- AC2 Items are picked at random from `waste_guide.json` (no repeats in one quiz; random seed injectable for tests).
- AC3 After each answer: right or wrong in words and icon, plus the item's tip.
- AC4 Final score "You got 4 of 5!" with an encouraging message suitable for all ages, and "Play again".
- AC5 Quiz logic is a pure service; tests with a fixed seed.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/02-ui-ux-requirements.md section 7, and story CITY-225 in docs/planning/rancho-student-stories.md.
Plan the quiz states first. Build the quiz as a pure service (app/services/city/waste_quiz.py) with an injectable random seed,
and connect it to the Recycling helper chat with a "Quiz me" chip. Tests in tests/unit/test_city_waste_quiz.py.
Run ruff and pytest.
```

---

## E. RanchoFix: more problem categories (CITY-121 to CITY-125)

Feature rules: doc 04 §4. Data: `data/city/fix_categories.json` and `data/city/fix_safety.json`.

### CITY-121 Streetlight and traffic signal (3 pts)
**Needs:** base RanchoFix (CITY-101 to 106).
- AC1 New category `streetlight` handled by **City Public Works**: the assistant asks for the 5-digit number on the pole (Skip allowed) or the nearest address and cross street, as the City's Public Works page asks. If the user mentions a downed or sparking wire, the safety gate takes over and points to SMUD (power lines are SMUD's).
- AC2 New category `traffic_signal` (Public Works). "Signal is dark or flashing at a busy intersection" triggers the safety panel (911 + Public Works 24-hour line) through `fix_safety.json`.
- AC3 Both have `ai_hint` text so photos can be classified.
- AC4 Tests: streetlight with and without a pole number, signal emergency, normal signal report.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md sections 4.2, 4.3 and Q8, and story CITY-121 in
docs/planning/rancho-student-stories.md. Plan first.
Add streetlight (City Public Works, optional 5-digit pole number question) and traffic_signal to data/city/fix_categories.json,
and the signal safety words to data/city/fix_safety.json. Ask me before changing shared code.
Tests in tests/unit/test_city_fix_categories.py. Run ruff and pytest.
```

### CITY-122 Neighborhood problems: abandoned vehicle, overgrown yard, carts left out (3 pts)
**Needs:** base RanchoFix.
- AC1 Three categories handled by Code Enforcement (Neighborhood Services), with phone from `city_contacts.json`.
- AC2 Abandoned vehicle asks "How long has it been there?" (chips); the description never includes the license plate (the AI is told not to read it, and a test checks the prompt says so).
- AC3 Each has `ai_hint`, `keywords` and `source_url`.
- AC4 Tests for typed detection of each category.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 4.2, NFR-IMG-03 in doc 03, and story CITY-122 in
docs/planning/rancho-student-stories.md. Plan first.
Add the three Code Enforcement categories to data/city/fix_categories.json (department and phone from city_contacts.json),
including the "how long" chips for abandoned vehicles. Make sure the vision instructions say never to read or repeat license plates.
Tests in tests/unit/test_city_fix_neighborhood.py. Run ruff and pytest.
```

### CITY-123 Storm drains and fallen trees (3 pts)
**Needs:** base RanchoFix.
- AC1 Categories `storm_drain` (blocked drain, standing water) and `tree` (fallen branch, tree damage) for Public Works.
- AC2 Safety words added: "flooding the road", "water over the road", "tree on power line", "tree blocking the road" → emergency panel.
- AC3 Tree on a power line also shows SMUD's emergency number from `data/smud/emergency_contacts.json` (through a service).
- AC4 Tests for each safety phrase and each normal report.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md sections 4.2 and 4.3, and story CITY-123 in
docs/planning/rancho-student-stories.md. Plan first.
Add storm_drain and tree categories and the new safety phrases in data/city/. For "tree on power line" reuse the SMUD emergency
phone through an existing service (no numbers in Python). Tests in tests/unit/test_city_fix_drain_tree.py. Run ruff and pytest.
```

### CITY-124 More than one problem in a photo (3 pts)
**Needs:** base RanchoFix.
- AC1 The vision step may return up to 3 labels; when there are 2 or more, the assistant asks "I see a pothole and graffiti. Which one do you want to report first?" with chips.
- AC2 After a request is saved, the assistant offers "Report the other one too" with the photo kept in memory (never on disk).
- AC3 Labels are still validated against the category list.
- AC4 Tests with a mocked vision result of 2 labels.

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md section 3.2 (vision helper) and 4, and story CITY-124 in
docs/planning/rancho-student-stories.md. Show me how the vision result will change before coding (ask me before changing
the shared classify_image signature; prefer a new optional parameter). Add the "which one first" step and "Report the other one too".
Tests in tests/unit/test_city_fix_multi.py. Run ruff and pytest.
```

### CITY-125 My demo requests (5 pts)
**Needs:** CITY-106.
- AC1 A "My demo requests" expander on the RanchoFix page lists requests saved **in this browser session** (IDs kept in session state): demo reference number, category, date, location.
- AC2 Typing a demo reference number ("RCC-20261127-A1B2C3") in the chat shows that saved request's summary if the file exists.
- AC3 Status always shows "Demo only, not sent to the City" (no fake progress).
- AC4 Reading files happens in `city_cases.py`, never in the page; an invalid ID format is rejected before any file is read.
- AC5 Tests: list, look up, unknown ID, bad format (including path tricks like "../").

**Prompt**
```text
Read CLAUDE.md, docs/requirements/04-city-features.md sections 3.2 and 4, NFR-CITY-02 in doc 03, and story CITY-125 in
docs/planning/rancho-student-stories.md. Plan first.
Add find_city_case(case_id) to app/services/city/city_cases.py that validates the RCC- ID with a strict regex before touching files,
keep the session's IDs in st.session_state from the page, and show the list in an expander. Tests in tests/unit/test_city_fix_lookup.py
(use the cases_dir fixture). Run ruff and pytest.
```

---

## Story index

| ID | Story | Pts | Needs |
|---|---|---|---|
| CITY-301 | Permit page and greeting | 3 | CITY-001 |
| CITY-302 | Permit data model and loader | 3 | CITY-006 |
| CITY-303 | Find the project from text | 3 | 301, 302 |
| CITY-304 | AI fallback to pick the project | 3 | 303 |
| CITY-305 | Follow-up questions | 5 | 303 |
| CITY-306 | Permit answer card | 3 | 305 |
| CITY-307 | Personal checklist and download | 3 | 306 |
| CITY-308 | No-guarantee guard | 3 | 306 |
| CITY-309 | Follow-up questions about the project | 5 | 306, 308 |
| CITY-310 | Project not listed: contact card | 3 | 303 |
| CITY-321 | EV charger, electrical panel | 3 | 302 |
| CITY-322 | Pool or spa, demolition | 3 | 302 |
| CITY-323 | Garage conversion, windows | 3 | 302, 305 |
| CITY-324 | Driveway / encroachment | 3 | 302 |
| CITY-401 | Grant page and greeting | 3 | CITY-001 |
| CITY-402 | Grant data model and loader | 3 | CITY-006 |
| CITY-403 | Eligibility questions | 5 | 401, 402 |
| CITY-404 | Preliminary eligibility rules | 5 | 403 |
| CITY-405 | Find matching programs | 3 | 404 |
| CITY-406 | Application checklist | 3 | 404 |
| CITY-407 | Deadlines and reporting card | 3 | 402 |
| CITY-408 | Draft proposal writer | 5 | 404 |
| CITY-409 | Edit and download the draft | 3 | 408 |
| CITY-410 | No-promise guard | 3 | 404 |
| CITY-221 | 20 more waste items | 3 | CITY-201–204 |
| CITY-222 | Typos and plurals search | 3 | CITY-201 |
| CITY-223 | Drop-off places card | 3 | CITY-203 |
| CITY-224 | Bulky pickup helper | 3 | CITY-201 |
| CITY-225 | Sorting quiz | 5 | 221 |
| CITY-121 | Streetlight and traffic signal | 3 | CITY-101–106 |
| CITY-122 | Neighborhood problems | 3 | CITY-101–106 |
| CITY-123 | Storm drains and fallen trees | 3 | CITY-101–106 |
| CITY-124 | More than one problem in a photo | 3 | CITY-101–106 |
| CITY-125 | My demo requests | 5 | CITY-106 |

**Total: 34 stories, 116 points.**
