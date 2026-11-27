"""SMUD + City Civic App - entry point. Run with:  streamlit run app/streamlit_app.py

What this file does on every run:
1. Checks the settings (stops with a clear message if keys are missing).
2. Registers the pages, grouped by section.
3. Runs the chosen page.

To add a page: create a file in app/views, add its path to app/config/routes.py,
then add one page(...) line below.
"""

import sys
from pathlib import Path

# `streamlit run app/streamlit_app.py` puts app/ on the import path, but our imports
# start with "app." (e.g. from app.services import ...), so add the repo root too.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import streamlit as st  # noqa: E402  (must come after the sys.path line above)

from app.config import routes  # noqa: E402
from app.config.settings import get_settings  # noqa: E402

APP_NAME = "Civic App"

st.set_page_config(page_title=APP_NAME, page_icon=":material/location_city:", layout="wide")

get_settings()  # fail fast if SUPABASE_URL / SUPABASE_PUBLISHABLE_KEY are missing


def page(path: str, title: str, icon: str, show: bool = True, **extra):
    """Small helper so each page is one readable line below."""
    return st.Page(
        path, title=title, icon=icon, visibility="visible" if show else "hidden", **extra
    )


pages = {
    "Home": [
        page(routes.HOME, "Home", ":material/home:", default=True),
    ],
    # "City": [ ... ],   city use-case pages go here
    # "SMUD": [ ... ],   SMUD use-case pages go here
}

current_page = st.navigation(pages, position="sidebar")
current_page.run()
