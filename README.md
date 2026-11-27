# SMUD + City Civic App

A **Streamlit** + **Supabase** app that brings City of Sacramento services and SMUD
(Sacramento Municipal Utility District) energy tools together. It is the final project
for the AI cohort: the trainer builds the base app, and students add features from
their own stories.

## Local setup (Windows, PowerShell)

You need Python 3.11 or newer, Git, and the Supabase **publishable** key (`sb_publishable_...`)
for the class project (your trainer shares it privately). Never use or share the
secret key (`sb_secret_...`).

```powershell
# 1. Get the code
git clone <your-team-repo-url>
cd SUMDCity-CivicApp-ShineAI

# 2. Create a virtual environment
py -3.11 -m venv .venv

# 3. Turn it on (your prompt then starts with "(.venv)")
.\.venv\Scripts\Activate.ps1
#    If PowerShell blocks scripts, run this once, then try again:
#    Set-ExecutionPolicy -Scope CurrentUser RemoteSigned

# 4. Install the pinned packages
python -m pip install -r requirements.txt

# 5. Create your settings file and fill in SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY
Copy-Item .env.example .env
notepad .env

# 6. Run the app (opens http://localhost:8501)
streamlit run app/streamlit_app.py

# 7. Lint and run the unit tests (no internet or keys needed)
ruff check .
python -m pytest tests/unit -q
```

Instead of `.env` you can use `.streamlit/secrets.toml` (copy `.streamlit/secrets.toml.example`).
Both files are git-ignored. If a setting is missing, the app stops and tells you which one.

## How the code is organized

```
app/
├── streamlit_app.py   # entry point: settings check and navigation
├── views/             # one file per screen
├── components/        # shared UI pieces
├── services/          # the only code that talks to Supabase
├── models/domain.py   # data shapes shared by services and pages
├── config/            # settings loading and page routes
└── utils/             # logging and small helpers
assets/                # images and styles
supabase/              # SQL migrations, seed data, database tests
tests/unit/            # fast tests, no internet needed
tests/integration/     # tests against a real test Supabase project
docs/                  # requirements, plan, architecture, design, deployment, training
scripts/               # trainer helper scripts
```

Layers: **page -> service -> Supabase table + security rule (RLS)**. Pages never import `supabase`.

## Building a story

1. Read your story in `docs/planning/` and `docs/requirements/`.
2. Add or fill in the page in `app/views` and the service functions in `app/services`.
3. Add unit tests in `tests/unit`.
4. `ruff check .` and `python -m pytest tests/unit -q` must pass before you open a PR.

See `CLAUDE.md` for the team rules.
