# data

Lookup and seed data the app reads. **No rates, ZIPs, phone numbers, rebates or keywords belong in Python code;**
they live here so they can be checked and updated in one place.

Load files only through `app/services/seed_data.py`, for example `load_json("smud/benchmarks.json")`.

```
data/
├── smud/              SMUD seed data (below)
├── city/              Rancho Cordova data (planned, story CITY-006; see docs/requirements/04-city-features.md)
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

## Changes from the original files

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
