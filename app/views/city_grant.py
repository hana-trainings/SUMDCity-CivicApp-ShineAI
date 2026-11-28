"""Grant navigator (RanchoGrant, doc 04 section 7, doc 02 screen S12).

A student feature: coming soon until the RanchoGrant stories (CITY-401 onward) are built.
"""

from app.components.layout import coming_soon, data_freshness, page_header
from app.services.seed_data import last_updated

page_header(
    "Grant navigator",
    "City funding for community groups in Rancho Cordova",
    ":material/volunteer_activism:",
    "city",
)
data_freshness(last_updated("city/grants.json"))
coming_soon(
    "Grant navigator is on the way.",
    "Soon community groups can find City grants, check preliminary eligibility "
    "and build a checklist.",
)
