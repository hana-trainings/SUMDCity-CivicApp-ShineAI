"""Civic App (SMUD + City) - entry point. Run with:  streamlit run app/streamlit_app.py

What this file does on every run:
1. Sets up the page and the shared styles.
2. Registers every page, grouped into Home / SMUD / Rancho Cordova.
3. Draws the app header, runs the chosen page, then draws the disclaimer footer.

To add a page: create a file in app/views, add its path to app/config/routes.py,
then add one entry to PAGES below. Pages draw their own page_header.
"""

import sys
from pathlib import Path

# `streamlit run app/streamlit_app.py` puts app/ on the import path, but our imports
# start with "app." (e.g. from app.services import ...), so add the repo root too.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import streamlit as st  # noqa: E402  (must come after the sys.path line above)

from app.components.layout import APP_NAME, app_header, page_footer, start_page  # noqa: E402
from app.components.style import inject_styles  # noqa: E402
from app.config import routes  # noqa: E402

# Centered layout reads best for chat (decision D4).
st.set_page_config(page_title=APP_NAME, page_icon=":material/location_city:", layout="centered")
inject_styles()

# (navigation group, section for the header, path, title, icon)
PAGES = [
    ("Home", "home", routes.HOME, "Home", ":material/home:"),
    ("SMUD", "smud", routes.SMUD_BILL, "Bill comparison", ":material/receipt_long:"),
    ("SMUD", "smud", routes.SMUD_ISSUE, "Report an issue", ":material/report:"),
    ("SMUD", "smud", routes.SMUD_INCENTIVES, "Incentive finder", ":material/savings:"),
    (
        "SMUD",
        "smud",
        routes.SMUD_INCENTIVES_LIVE,
        "Incentive live search",
        ":material/travel_explore:",
    ),
    ("SMUD", "smud", routes.SMUD_EQUIPMENT, "Equipment advisor", ":material/schedule:"),
    (
        "Rancho Cordova",
        "city",
        routes.CITY_FIX,
        "Report a street problem",
        ":material/construction:",
    ),
    ("Rancho Cordova", "city", routes.CITY_GREEN, "Recycling helper", ":material/recycling:"),
    ("Rancho Cordova", "city", routes.CITY_PERMIT, "Permit helper", ":material/assignment:"),
    (
        "Rancho Cordova",
        "city",
        routes.CITY_GRANT,
        "Grant navigator",
        ":material/volunteer_activism:",
    ),
]

navigation: dict[str, list] = {}
section_by_path: dict[str, str] = {}
for group, section, path, title, icon in PAGES:
    page = st.Page(path, title=title, icon=icon, default=(path == routes.HOME))
    navigation.setdefault(group, []).append(page)
    section_by_path[page.url_path] = section

current_page = st.navigation(navigation, position="sidebar")
app_header(section_by_path.get(current_page.url_path, "home"))  # type: ignore[arg-type]
start_page()
current_page.run()
page_footer()  # full disclaimer box, unless a chat page already showed its one-line version
