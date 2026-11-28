# scripts

Helper scripts for the trainer. Students do not need to run these.

| Script | Status | What it does |
|---|---|---|
| `refresh_smud_data.py` | **Planned** (SMUD-701, see `docs/requirements/05-smud-data-refresh-tool.md`) | Refreshes `data/smud/` from smud.org when run (validated values only); `--preview` only shows changes |
| `refresh_city_data.py` | **Planned** (CITY-701 to 705, see `docs/requirements/06-city-data-refresh-tool.md`) | Refreshes `data/city/permits.json` when run (validated values only); reads browser-saved pages from `scripts/city_sources/` when the City site blocks it; `--preview` only shows changes |

Reports written by scripts go to `scripts/output/` (git-ignored). Browser-saved City pages go in `scripts/city_sources/` (git-ignored).
