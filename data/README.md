# data

Lookup and seed data the app reads. **No rates, ZIPs, phone numbers, rebates or keywords belong in Python code;**
they live here so they can be checked and updated in one place.

Load files only through `app/services/seed_data.py`, for example `load_json("smud/benchmarks.json")`.

```
data/
├── smud/              SMUD seed data (below)
├── city/              Rancho Cordova data (below; feature rules in docs/requirements/04-city-features.md)
└── submitted_cases/   demo case files written at runtime (git-ignored, never commit)
```

## smud/

Copied on 2026-11-27 from the previous cohort's repo (`SMUD - BillComparision/app/data/`).
Most values were scraped from smud.org on 2026-07-05. ZIP averages are illustrative demo values.

| File | Used by | What's in it |
|---|---|---|
| `smud_territory.json` | Territory check (Bill, Report Issue, Incentives; City can reuse it) | Allowed ZIPs, `958` prefix, excluded ZIPs and city keywords, official lookup link |
| `benchmarks.json` | Bill Comparison | ZIP averages (show only if cohort ≥ 50), similar-home groups, service-area average, privacy note, **housing defaults** |
| `tou_schedules.json` | Equipment Advisor | Peak window, Time-of-Day rates, appliance kWh profiles |
| `rates.json` | Reference only (no in-scope feature reads it) | Plan rate breakdowns, other utilities' average bills |
| `incentives.json` | Incentive Finder | 14 programs, EV advisor contacts |
| `emergency_contacts.json` | Safety gate, emergency panel | 911, SMUD emergency, outage and streetlight phones, safety instructions |
| `dark_streetlight_schema.json` | Streetlight flow chips | Light types, problems, city–ZIP pairs, street suffixes, property locations |
| `power_theft_schema.json` | Power theft flow | Location, contact and month choices, incident year bounds |
| `issue_forms.json` | Case receipt | Official SMUD form links and the hazardous-streetlight note (use only the links) |
| `metadata.json` | "Data last updated" caption | Refresh date and source links |
| `issue_keywords.json` | Safety gate, report-type detection | **New in this repo.** Emergency keywords and types, streetlight / power theft / pole graffiti keywords |

## city/

Built on 2026-11-27 (story CITY-006) from City pages the trainer saved in a browser
(`scripts/city_sources/`, git-ignored) and the Atlas Disposal 2026 Residential Guide. The City
website blocks automated tools, so these files were not scraped. Every entry has `source_url` and
`verified_on`; pages must show when the data was last refreshed (NFR-CITY-04).

| File | Used by | What's in it |
|---|---|---|
| `city_area.json` | City area check (RanchoFix) | Core ZIPs 95670, 95742; shared ZIPs 95655, 95827, 95830; messages; County Parcel Viewer link. **ZIPs not confirmed by the City** (doc 04 Q5) |
| `city_contacts.json` | All City features | City Hall (and after-hours menu), Public Works, Code Enforcement, Animal Services, Permit Services, CEIF, Housing (CDBG), Atlas Disposal; links to Rancho Cordova Connect, Rancho Cordova Online, Parcel Viewer |
| `fix_categories.json` | RanchoFix | 5 base categories with department, `contact_key`, AI hint, keywords, optional questions |
| `fix_safety.json` | RanchoFix safety gate | Emergency keywords and the emergency panel content |
| `waste_guide.json` | RanchoGreen | 5 bins with yes/no lists, 48 items, curbside programs (batteries, oil, sharps, bulky), 4 drop-off sites |
| `permits.json` | RanchoPermit, City refresh tool (doc 06) | Shared permit facts (apply online, expiry, review time, fees note) and 8 base projects from the City's "Do I Need a Permit?" chart and Forms page |
| `grants.json` | RanchoGrant | CEIF (FY 2026/27 cycle, criteria, restrictions, documents, reporting), Community Micro Grant, CDBG |

### Known gaps (check before relying on them)

| Item | Status |
|---|---|
| Illegal dumping department | Not confirmed by the City; stored as Code Enforcement with `department_to_verify: true` (doc 04 Q4) |
| Code Enforcement phone | No direct number on its page; City Hall number used |
| Trash cart color | Not named in the 2026 guide (`cart_color: null`) |
| CEIF maximum grant amount | Not stated in the FY 2026/27 document (`amount_max: null`) |
| NARS hours and limits, CEIF portal URL | From pages loaded during research (County HHW page, Submittable), not from the trainer's saved copies |
| Pizza box | The guide doesn't name it; answer inferred from "food-soiled paper" and "cardboard" (`inferred` field) |

### City change log

| Date | File | Change |
|---|---|---|
| 2026-11-27 | all `city/` files | First version (CITY-006) |
| 2026-11-28 | `waste_guide.json` | Added `safety.emergency_words` and `safety.dont_touch_words` (CITY-204) so the trainer can review the safety triggers, like `issue_keywords.json`. No facts changed |
| 2026-11-28 | `fix_safety.json` | Added `hazard_groups` (word groups, any order) after a live check found "a tree fell and is blocking the road" missed the exact phrases. No facts changed |
| 2026-12-06 | `grants.json` | Added `questions` and `red_flags` (CITY-403, CITY-404): hand-written chip labels and keyword rules for the Grant navigator chat. On CDBG, added `needs_staff_review: true` (the federal rules can't be checked by our questions) and `fit_note` (the wording from story CITY-405 AC3). No dates, amounts or contacts changed, so `last_updated` stays 2026-11-27 |

## Changes from the original SMUD files

| File | Change | Why |
|---|---|---|
| `tou_schedules.json` | Rates set to SMUD's 2026 standard Time-of-Day (5–8 p.m.) **summer** prices: peak $0.3765, mid-peak $0.2139, off-peak $0.1550; non-summer prices added under `seasons` | The copy had peak = off-peak = $0.155, so every savings estimate was $0. Source: [SMUD rate details](https://www.smud.org/Rate-Information/Residential-rates/Time-of-Day-5-8pm-Rate/Rate-details) |
| `rates.json` | `summer_peak_rate` fixed the same way; mid-peak and non-summer values added | Same bug |
| `benchmarks.json` | Added `housing_defaults` and `housing_type_benchmark_group` | The defaults were hard-coded in old Python; `townhouse` (in the spec) had no data, so it uses the single-family values |
| `issue_keywords.json` | New file; later added `emergency.imminent_danger_patterns` (regex, e.g. "on fire", "someone is hurt") | Safety keywords were hard-coded in old Python; the trainer should be able to review every safety trigger without reading code |
| `issue_keywords.json` | Added `emergency.hazard_words` (object + state word groups, e.g. "line" + "down", "meter" + "smoking") and the `flames` imminent-danger pattern | Review found everyday phrases ("the power lines are down", "tree fell on power line") slipped past the exact keyword list |
| `issue_forms.json` | Added `forms.power_theft.official_url` (`https://www.smud.org/Customer-Support/Power-Theft-Form`) | Power theft receipts had no official link; URL came from the old repo's code and returned HTTP 200 on 2026-11-27 |

## Rules the code must follow

- **Territory wins over chip lists.** `dark_streetlight_schema.json` lists Roseville (95661, 95678, 95747) and Folsom 95762, which the territory check rejects. Build the city chips by filtering `cityZips` through the territory check; don't show a choice the app will then refuse.
- `super_off_peak_rate_per_kwh` is carried over from the old file and was **not** re-verified. Don't use it.
- `power_theft_schema.json` `maxIncidentYear` is 2100; the app must also reject dates in the future.
- `evidenceTypes` and `severityLevels` (power theft) are not used by any flow step.
- Language helpers (skip, confirm and "no contact" phrases, light-type nicknames, date patterns) stay as constants in their service file, covered by unit tests.

## Updating data

A refresh tool is **planned** (story SMUD-701, `docs/requirements/05-smud-data-refresh-tool.md`):
`python scripts/refresh_smud_data.py` will refresh the data from smud.org when run (validated values only;
`--preview` just shows changes). City permit data gets its own tool (doc 06). Do **not** reuse the previous cohort's scraper: it saved the off-peak price as the peak
price and overwrites files without review.

Until the tool exists, update by hand:

1. Check the source page listed in the file (`source_url`) or in `metadata.json` → `urls`.
2. Change the JSON, keep the same keys.
3. Update `last_updated` in that file and add a row to "Changes" above.
4. Run `python -m pytest tests/unit -q`.
