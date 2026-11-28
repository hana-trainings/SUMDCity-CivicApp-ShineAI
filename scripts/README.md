# scripts

Helper scripts for the trainer. Students do not need to run these.

| Script | Status | What it does |
|---|---|---|
| `refresh_smud_data.py` | **Planned** (SMUD-701, see `docs/requirements/05-smud-data-refresh-tool.md`) | Refreshes `data/smud/` from smud.org when run (validated values only); `--preview` only shows changes |
| `refresh_city_data.py` | **Built** (CITY-701 to 704; waste guide CITY-705 later, see `docs/requirements/06-city-data-refresh-tool.md`) | Refreshes `data/city/permits.json` and the Permit Services contact when run (validated values only); reads browser-saved pages from `scripts/city_sources/` when the City site blocks it; checks every link in `data/city/`; `--preview` only shows changes |

Reports written by scripts go to `scripts/output/` (git-ignored). Browser-saved City pages go in `scripts/city_sources/` (git-ignored).

## City data refresh (`refresh_city_data.py`)

Run from the repo root with the virtual environment on:

```powershell
python scripts/refresh_city_data.py                 # refresh: read pages, validate, WRITE changes, print report
python scripts/refresh_city_data.py --preview       # same, but write nothing
python scripts/refresh_city_data.py --saved-only    # no live requests: read only the saved pages
python scripts/refresh_city_data.py --only permits  # permits | contacts | links
python scripts/refresh_city_data.py --sources-dir D:\saved-pages   # saved pages somewhere else
```

**The City website blocks automated tools** (HTTP 403). The tool makes one polite request per page and,
when blocked, uses the copy you saved. It never tries to get around the block. Save each page in a normal
browser with **Print -> Save as PDF** (download the chart PDF directly) into `scripts/city_sources/permits/`:

| Page (URL in `data/city/permits.json` -> `sources`) | Save as |
|---|---|
| "Do I Need a Permit?" chart | `do-i-need-a-permit.pdf` |
| Forms and Resources | `forms-and-resources.pdf` |
| Building and Safety | `building-and-safety.pdf` |
| Contact Us | `contact-us.pdf` |

The report lists any page that is missing ("Save this page") or older than 120 days ("Re-save this page").

**What it may change:** each project's `permit_required`, `exempt_when` and `forms` links; `shared.apply_url`;
the Permit Services phone and email in `city_contacts.json`. Hand-written text, the list of projects and
everything else stay as they are. Chart rows that match no project are listed as "New on City site"; add
them by hand. `exempt_when` is compared by its numbers (7 feet, 120 square feet, 10% / 1,000 square feet):
the friendly wording stays unless the chart's numbers change.

**Safety:** a writing run refuses to start if `data/city/` has uncommitted changes. After it writes,
review with `git diff`, undo with `git restore data/`. A change from "permit needed" (`yes`) to "no permit"
(`no`) is always blocked for a human check, and links off `cityofranchocordova.org` are rejected.
Written files get `verified_on` / `last_updated`, and a row in "City change log" in `data/README.md`;
the unit tests run after every write.

**Exit codes:** 0 done (written, or nothing to change) · 1 preview found changes · 2 a change was blocked
(or tests failed after writing) · 3 a page needs saving and there is no saved copy · 4 refused (uncommitted
changes in `data/city/`).

The report is printed and saved to `scripts/output/city-refresh-YYYYMMDD.md`.
