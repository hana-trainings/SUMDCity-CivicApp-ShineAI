"""Page file paths, in ONE place.

Paths are relative to app/streamlit_app.py (that is how Streamlit resolves them).
Use these constants with st.page_link / st.switch_page instead of typing paths.

Why the folder is called "views" and not "pages": if a folder named "pages" sits next
to the entry script, Streamlit starts in its OLD multipage mode and can run a page
without app/streamlit_app.py. Then "from app..." imports fail. Keep the name "views".
"""

HOME = "views/home.py"

# SMUD section
SMUD_BILL = "views/smud_bill_comparison.py"
SMUD_ISSUE = "views/smud_report_issue.py"
SMUD_INCENTIVES = "views/smud_incentive_finder.py"
SMUD_INCENTIVES_LIVE = "views/smud_incentive_live.py"
SMUD_EQUIPMENT = "views/smud_equipment_advisor.py"

# Rancho Cordova section (doc 04, doc 02 section 6.1)
CITY_FIX = "views/city_fix.py"
CITY_GREEN = "views/city_green.py"
CITY_PERMIT = "views/city_permit.py"
CITY_GRANT = "views/city_grant.py"
