# SMUD + City Civic App: rules for Claude Code

A Streamlit app that combines City of Rancho Cordova and SMUD use cases.
It is the final project for an AI cohort: the trainer builds the base app, then
students add features from their own stories. Keep the architecture simple.

## Read first
- Overview and decisions: `docs/requirements/00-consolidated-requirements.md`
- Stories: `docs/requirements/01-smud-features-user-stories.md` (City: `04-city-features.md`; student City stories with prompts: `docs/planning/rancho-student-stories.md`)
- Look and feel, for EVERY page: `docs/requirements/02-ui-ux-requirements.md` (tokens, components, chat rules, PR checklist)
- Security, safety, testing: `docs/requirements/03-non-functional-requirements.md`
- SMUD behavior source of truth: `docs/requirements/source/smud-streamlit-rebuild-requirements.md` (never edit it; it wins on SMUD behavior)
- Lookup data (rates, ZIPs, phones, keywords) and its rules: `data/README.md`. Never hard-code these in Python
- Plan and story assignments: `docs/planning/`

## Layers (explain these to the student when asked)
page (`app/views`) -> service (`app/services`) -> seed JSON in `data/` / OpenAI / smud.org
Pages never read files or call APIs directly. Reusable UI is in `app/components`. Business rules live in services.
Styling: theme in `.streamlit/config.toml`, CSS only in `app/components/style.py` with `.st-key-*` selectors, never CSS in `app/views`.
Safety: the Report Issue (SMUD) and RanchoFix (City) emergency checks run before anything else and never create a case. City photos and messages pass the moderation check first; photos are never saved.

## Rules
- Build only the story you are asked for. Touch only its files. Ask before changing `app/streamlit_app.py`, `requirements.txt`, service or component signatures, or any merged migration (add a NEW migration file instead).
- Never read, print or commit `.env`, `.streamlit/secrets.toml` or any key. The app uses only the Supabase publishable key (`sb_publishable_...`); the secret key (`sb_secret_...`) is never used in the app.
- Add files to git by name, never `git add -A`. Never push to `main`. Never merge a PR.
- Keep code beginner-friendly: clear names, short functions, a comment for each non-obvious "why", type hints on service functions.
- Prefer plain Streamlit widgets and simple Python over new libraries or patterns.
- If a test fails, say whether the test or the code is wrong before changing anything. Never delete a test to get green.

## Commands (venv active)
- Run: `streamlit run app/streamlit_app.py`
- Lint: `ruff check .`
- Tests: `python -m pytest tests/unit -q`

## Skills
- Streamlit pages and components: `developing-with-streamlit`
- SQL, migrations, security rules: `supabase-postgres-best-practices`
- Layout, color, accessibility: `ui-ux-pro-max`

## When reviewing (a separate, read-only session)
Report only. Do not edit files. Check scope, acceptance criteria, secrets, role checks and tests. End with VERDICT, BLOCKERS, SHOULD FIX, NOT CHECKED.
