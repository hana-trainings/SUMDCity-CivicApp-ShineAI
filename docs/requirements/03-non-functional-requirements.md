# 03 - Non-Functional Requirements

| | |
|---|---|
| **Applies to** | All features (SMUD and City) unless a requirement says otherwise |
| **Related docs** | [00 Consolidated](00-consolidated-requirements.md) · [01 SMUD Stories](01-smud-features-user-stories.md) · [02 UI/UX](02-ui-ux-requirements.md) · [04 City](04-city-features.md) · [06 City Data Refresh](06-city-data-refresh-tool.md) |
| **Source** | [source/smud-streamlit-rebuild-requirements.md](source/smud-streamlit-rebuild-requirements.md) §3, §4, §7, §11, §12 |

Priority: **Must** = required for done · **Should** = expected unless agreed otherwise.

---

## 1. Secrets and security (NFR-SEC)

| ID | Requirement | Priority |
|---|---|---|
| NFR-SEC-01 | `OPENAI_API_KEY` is read only from `st.secrets` or `.env` / environment. Never hard-coded, printed, logged or shown in the UI (setup messages name the setting, never the value). | Must |
| NFR-SEC-02 | `.env`, `.streamlit/secrets.toml` and `data/submitted_cases/case_*.json` are git-ignored. `.env.example` holds names only. | Must |
| NFR-SEC-03 | Error details never reach the browser (`showErrorDetails = "none"`); full errors go to the terminal log. | Must |
| NFR-SEC-04 | Uploaded files: bill PDFs (SMUD) and photos JPG/PNG/WEBP (City, see NFR-IMG); max 5 MB; read in memory, never saved to disk. | Must |
| NFR-SEC-05 | User text shown via `st.markdown`/`st.html` is escaped; never insert raw user input into HTML. | Must |
| NFR-SEC-06 | The app only calls OpenAI (chat, vision, moderation) and `https://www.smud.org/api/sitecore/Search/PageFullAjax`. No calls to production SMUD OMS/CS systems (source §2, §13) or any City system (Rancho Cordova Connect, Rancho Cordova Online, Submittable). City websites are read only by the trainer's refresh tool (doc 06). | Must |

## 2. Safety (NFR-SAFE)

| ID | Requirement | Priority |
|---|---|---|
| NFR-SAFE-01 | The emergency check runs on **every** Report Issue message **before** any LLM call or field extraction. It is rule-based (keywords + issue types), so it works without OpenAI. | Must |
| NFR-SAFE-02 | Emergency status never writes a case file and blocks normal intake until Start over (source §6.3.1). | Must |
| NFR-SAFE-03 | Safety copy and phone numbers come from `emergency_contacts.json`; 911 is always listed first. | Must |
| NFR-SAFE-04 | The app never says power is safe, restored or fixed (source §2 non-goals). | Must |

## 3. Privacy (NFR-PRIV)

| ID | Requirement | Priority |
|---|---|---|
| NFR-PRIV-01 | ZIP benchmarks are shown only when `cohort_size >= minimum_cohort_size` (50). | Must |
| NFR-PRIV-02 | No neighbor-level or identifiable data is shown; the `privacy_note` from the seed appears with bill results. | Must |
| NFR-PRIV-03 | Reporter names, phones, emails and addresses are stored only in the local case file. They are never logged and never sent to the LLM beyond what the current turn needs. | Must |
| NFR-PRIV-04 | Logs record events (module, step, case ID, error type), not personal data. | Must |

## 4. LLM use (NFR-LLM)

| ID | Requirement | Priority |
|---|---|---|
| NFR-LLM-01 | One wrapper (`app/services/llm.py`) for all OpenAI calls; model from `OPENAI_MODEL` (default `gpt-4o-mini`); timeout ≤ 30 s; JSON response format for structured turns. | Must |
| NFR-LLM-02 | **Server-side validation always wins** (source §7.3): enums, ZIP/territory, skips and confirmation are checked in Python before use. The LLM can never submit a case by itself. | Must |
| NFR-LLM-03 | Explanations of search results and incentives use only facts present in the provided data. No invented rebate amounts, dates or eligibility. | Must |
| NFR-LLM-04 | Missing or invalid key → Setup needed card; rule-based features keep working (source §7.3, §12). | Must |
| NFR-LLM-05 | System prompts keep the assistant on topic (SMUD energy and the app's tools), friendly and age-appropriate; off-topic requests get a polite redirect. | Should |

## 5. Data and configuration (NFR-DATA)

| ID | Requirement | Priority |
|---|---|---|
| NFR-DATA-01 | Rates, benchmarks, incentives, territory, contacts, emergency keywords, schemas and URLs come from JSON in `data/smud/` (City: `data/city/`). No amounts, rates or safety keywords hard-coded in Python (source §2 non-goals). Inventory and change log: `data/README.md`. | Must |
| NFR-DATA-02 | Seed files are loaded through `app/services/seed_data.py` with `functools.lru_cache`; the `metadata.json` vintage is shown as "Data last updated". | Should |
| NFR-DATA-04 | Any change to a seed file updates its `last_updated` and adds a row to the change table in `data/README.md`. | Should |
| NFR-DATA-05 | Running a refresh tool refreshes the data, but only values that pass its validation rules are written (SMUD: doc 05 §6; City: doc 06 §6), and only when `data/` has no uncommitted changes, so every refresh is reviewable with `git diff` and reversible. Refreshing is a trainer command-line task, never an app feature. | Must |
| NFR-DATA-06 | The City refresh tool never works around website bot protection (no fake User-Agent, headless browser, proxies or copied cookies). Blocked pages are read from copies the trainer saved in a browser (doc 06 §2). | Must |
| NFR-DATA-03 | Case files are valid JSON, one file per case, named `case_<case_id>.json`, written to `CASES_DIR` or `data/submitted_cases/`. | Must |

## 6. External services (NFR-EXT)

| ID | Requirement | Priority |
|---|---|---|
| NFR-EXT-01 | smud.org search uses `httpx` with a 10 s timeout and User-Agent `SMUD-Assistant-Educational-Demo/2.0`. | Must |
| NFR-EXT-02 | If smud.org is down or returns nothing, the page shows a friendly fallback and the catalog results still work. | Must |
| NFR-EXT-03 | Live search results are cached for 1 hour per query (a small in-memory cache in `smud_search.py`, so the service stays plain Python) to stay polite to smud.org. Failed searches are not cached. | Should |

## 7. Performance (NFR-PERF)

| ID | Requirement | Priority |
|---|---|---|
| NFR-PERF-01 | Non-LLM pages and rule-based replies render in under 2 s locally. | Should |
| NFR-PERF-02 | Any wait over ~1 s shows a thinking indicator (doc 02 §7). | Must |
| NFR-PERF-03 | PDF parsing of a normal 2–4 page bill finishes in under 5 s. | Should |

## 8. Usability and accessibility (NFR-UX)

| ID | Requirement | Priority |
|---|---|---|
| NFR-UX-01 | All pages follow doc 02 (tokens, components, chat rules, checklist). | Must |
| NFR-UX-02 | WCAG 2.1 AA contrast; works at 390 px width; touch targets ≥ 44 px. | Must |
| NFR-UX-03 | Report Issue is chat-only; no multi-field form page (source §6.3.0). | Must |
| NFR-UX-04 | Disclaimers from doc 02 §9.3 appear on every results view. | Must |

## 9. Branding and content (NFR-BRAND)

| ID | Requirement | Priority |
|---|---|---|
| NFR-BRAND-01 | No official SMUD or City logos, seals or trademarked artwork. Names are used only to describe the demo ("for SMUD customers"). The app always says it is not official software. | Must |
| NFR-BRAND-02 | All text, examples and test data are suitable for all ages. | Must |

## 10. Code quality (NFR-QUAL)

| ID | Requirement | Priority |
|---|---|---|
| NFR-QUAL-01 | Layers: views → services → data/APIs. Views contain no business rules, no file I/O, no HTTP or OpenAI calls. | Must |
| NFR-QUAL-02 | Pydantic models for inputs and results (source §9) in `app/models/`. | Must |
| NFR-QUAL-03 | `ruff check .` passes; type hints on service functions; short functions; a comment for each non-obvious "why". | Must |
| NFR-QUAL-04 | New packages are pinned in `requirements.txt` and approved by the trainer. | Must |

## 11. Testing (NFR-TEST)

| ID | Requirement | Priority |
|---|---|---|
| NFR-TEST-01 | `python -m pytest tests/unit -q` runs offline: OpenAI and smud.org are mocked; no real keys needed (CI has none). | Must |
| NFR-TEST-02 | Unit tests cover (source §12 Engineering): territory rules, emergency router, bill comparison math and cohort rule, PDF extraction (text and scanned), incentive matching, equipment math, at least one streetlight and one power theft flow path end to end, case ID format and "no file on emergency". | Must |
| NFR-TEST-03 | Flow tests include the tricky paths: UD skip, phone decline, "no contact", one-line address, out-of-territory submit. | Must |
| NFR-TEST-04 | Page smoke tests with `streamlit.testing.v1.AppTest` for each page (renders without exceptions, with and without the API key). | Should |
| NFR-TEST-05 | The demo conversation starters (doc 01) are run by hand before each release. | Should |

## 12. Deployment and operations (NFR-DEP)

| ID | Requirement | Priority |
|---|---|---|
| NFR-DEP-01 | Runs locally with `streamlit run app/streamlit_app.py` after `pip install -r requirements.txt` (Python 3.12, same as CI). | Must |
| NFR-DEP-02 | Deploys to Streamlit Community Cloud with secrets in the app's Secrets box. Case files there are temporary (they vanish on restart); set `CASES_DIR` if needed and say so in the README. | Should |
| NFR-DEP-03 | CI (GitHub Actions) runs lint and unit tests on every pull request. | Must |

## 13. City features (NFR-IMG, NFR-MOD, NFR-CITY)

| ID | Requirement | Priority |
|---|---|---|
| NFR-IMG-01 | Photos: JPG, PNG or WEBP, max 5 MB. Prepared by `app/services/images.py`: all metadata removed (including GPS), long side ≤ 1024 px, re-encoded as JPEG before it goes to OpenAI. | Must |
| NFR-IMG-02 | Photos are never saved to disk or in case files (case files store `photo_attached: true/false` only) and never logged. | Must |
| NFR-IMG-03 | Photo pages remind users not to include faces or license plates; AI descriptions never describe people, faces or plates. | Must |
| NFR-MOD-01 | Every City photo and typed City message passes the OpenAI moderation check (`app/services/moderation.py`) before any other AI call. Flagged content gets a polite redirect and nothing is saved. If the check fails, photos are refused and text continues only through rule-based steps. | Must |
| NFR-MOD-02 | All City prompts, examples, chips and test data are suitable for all ages (training groups may include minors); safety notes for dangerous items say "Ask an adult to help". | Must |
| NFR-CITY-01 | Vision and chat results are validated against the labels in `data/city/` (categories, bins, projects, programs). Anything else becomes `unknown` and the user chooses. Departments, bins, permit answers, eligibility and deadlines always come from data, never from the model. | Must |
| NFR-CITY-02 | City demo requests use IDs `RCC-YYYYMMDD-XXXXXX`, are written as `city_<id>.json` with `sent_to_city: false`, and every receipt says the number is not real and nothing was sent to the City. `data/submitted_cases/city_*.json` is git-ignored. | Must |
| NFR-CITY-03 | Permit and grant answers never state approval, never quote fees, never promise funding, and end with "Preliminary information only. Confirm with the City before you start or apply." The approval-claim guard in `llm.py` is extended to permit and grant wording. | Must |
| NFR-CITY-04 | Every entry in `data/city/` has `source_url` and `verified_on`. Every City page shows "Data last refreshed: <date>" with a tooltip explaining the data may have changed since then (doc 04 §3.3). Past grant cycles are shown as closed, never as open. | Must |
| NFR-CITY-05 | RanchoFix runs its rule-based safety gate (`data/city/fix_safety.json`) on every message and photo description before anything else; an emergency never writes a file. | Must |
| NFR-CITY-06 | Unit tests mock OpenAI (chat, vision and moderation); no test sends a real photo or calls a City website. | Must |
