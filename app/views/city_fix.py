"""Report a street problem (RanchoFix, doc 04 section 4, doc 02 screen S9).

Coming soon until the RanchoFix stories (CITY-101 onward) are built.
"""

from app.components.layout import coming_soon, page_header

page_header(
    "Report a street problem",
    "Potholes, damaged sidewalks, graffiti and illegal dumping in Rancho Cordova",
    ":material/construction:",
    "city",
)
coming_soon(
    "Report a street problem is on the way.",
    "Soon you can send a photo or describe the problem, and the assistant will help you "
    "prepare a demo request for the City.",
)
