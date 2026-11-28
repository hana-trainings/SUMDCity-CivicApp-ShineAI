# Civic App: SMUD energy tools + City services

A **Streamlit** app that brings SMUD (Sacramento Municipal Utility District) energy tools and,
later, City of Rancho Cordova services together in one friendly, chat-first assistant.
It is the final project for the AI cohort: the trainer builds the base app, and students add
features from their own stories.

> **Educational demo.** Not official SMUD or City software. Estimates and preliminary
> eligibility only. Issue reports are saved on your computer and are **not** sent to SMUD.

## What it does

| Page | What you can do |
|---|---|
| Home | Pick a tool; safety reminder for downed power lines |
| Bill comparison | Describe your bill (or upload the PDF) and compare it with your ZIP, similar homes and the SMUD average |
| Report an issue | Report a dark streetlight or power theft by chat; emergencies show safety steps and phone numbers instead |
| Incentive finder | Find SMUD rebates for EV chargers, heat pumps, appliances and more, plus live smud.org results |
| Incentive live search | Ask in plain words; get smud.org results explained simply |
| Equipment advisor | See what you could save by running appliances outside the 5–8 PM weekday peak |
| Report a street problem (City) | RanchoFix: photo of a pothole, sidewalk, graffiti or dumping → demo service request *(in progress)* |
| Recycling helper (City) | RanchoGreen: photo or name of an item → which cart or drop-off *(in progress)* |
| Permit helper (City) | RanchoPermit: "Do I need a permit?" + checklist *(student stories)* |
| Grant navigator (City) | RanchoGrant: City funding, eligibility, checklist, draft proposal *(student stories)* |

## Local setup (Windows, PowerShell)

You need Python 3.12, Git, and an **OpenAI API key** for the chat assistant
(your trainer explains how to get one). Rule-based tools still work without the key.

```powershell
# 1. Get the code
git clone <your-team-repo-url>
cd SUMDCity-CivicApp-ShineAI

# 2. Create a virtual environment (Python 3.12)
py -3.12 -m venv .venv

# 3. Turn it on (your prompt then starts with "(.venv)")
.\.venv\Scripts\Activate.ps1
#    If PowerShell blocks scripts, run this once, then try again:
#    Set-ExecutionPolicy -Scope CurrentUser RemoteSigned

# 4. Install the pinned packages
python -m pip install -r requirements.txt

# 5. Create your settings file and set OPENAI_API_KEY (OPENAI_MODEL defaults to gpt-4o-mini)
Copy-Item .env.example .env
notepad .env

# 6. Run the app (opens http://localhost:8501)
streamlit run app/streamlit_app.py

# 7. Lint and run the unit tests (no internet or keys needed)
ruff check .
python -m pytest tests/unit -q
```

Instead of `.env` you can use `.streamlit/secrets.toml` (copy `.streamlit/secrets.toml.example`).
Both files are git-ignored. Never commit or share your key.

| Setting | Required | Meaning |
|---|---|---|
| `OPENAI_API_KEY` | For chat assistant | Your OpenAI key. Missing key = "Setup needed" card; rule-based tools still work |
| `OPENAI_MODEL` | No | Default `gpt-4o-mini` |
| `CASES_DIR` | No | Where demo case files are saved. Default `data/submitted_cases/`. On Streamlit Cloud files are temporary |

Good to know: errors in the browser are generic on purpose. See the full error in the terminal,
or run `streamlit run app/streamlit_app.py --client.showErrorDetails=full` while developing.

## How the code is organized

```
app/
├── streamlit_app.py   # entry point: navigation, app header, footer
├── views/             # one file per page (smud_*.py, city_*.py)
├── components/        # shared UI: layout, chat panel, styles, per-module result blocks
├── services/          # all logic, plain Python (no Streamlit): territory, llm, seed_data
│   └── smud/          # SMUD module logic
├── models/            # Pydantic data shapes
├── config/            # settings and page routes
└── utils/             # logging
data/
├── smud/              # SMUD lookup data (rates, ZIPs, phones, rebates, keywords), see data/README.md
├── city/              # Rancho Cordova data (later)
└── submitted_cases/   # demo case files (git-ignored)
tests/unit/            # fast offline tests (OpenAI and smud.org are mocked)
docs/requirements/     # requirements: start with 00-consolidated-requirements.md
```

Layers: **page -> service -> data / OpenAI / smud.org**. Pages never read files or call APIs.
Look and feel: `docs/requirements/02-ui-ux-requirements.md`.

## Building a story

1. Read your story: SMUD in `docs/requirements/01-smud-features-user-stories.md`, City in `docs/planning/rancho-student-stories.md`
   (each City story has an AI prompt to paste). Who builds what: `docs/planning/rancho-work-planner.md`.
2. Add or fill in the page in `app/views` and the logic in `app/services`. Reuse `chat_panel`
   and the layout components; never write CSS in a page.
3. Add unit tests in `tests/unit`.
4. `ruff check .` and `python -m pytest tests/unit -q` must pass before you open a PR.

See `CLAUDE.md` for the team rules.

## Claude Code skills (optional)

`CLAUDE.md` refers to three Claude Code skills: `developing-with-streamlit`,
`supabase-postgres-best-practices` and `ui-ux-pro-max`. They are written by other people, so
they are **not** included in this repo. `skills-lock.json` lists where each one comes from;
install them into `.claude/skills/` (git-ignored) if you want Claude Code to use them.
