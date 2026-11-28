"""Report a street problem (RanchoFix, doc 04 section 4, doc 02 screen S9).

Coming soon until the RanchoFix stories (CITY-101 onward) are built.
"""

from app.components.layout import coming_soon, data_freshness, page_header
from app.services.seed_data import last_updated

page_header(
    "Report a street problem",
    "Potholes, damaged sidewalks, graffiti and illegal dumping in Rancho Cordova",
    ":material/construction:",
    "city",
)
data_freshness(last_updated("city/fix_categories.json"))
coming_soon(
    "Report a street problem is on the way.",
    "Soon you can send a photo or describe the problem, and the assistant will help you "
    "prepare a demo request for the City.",
)
