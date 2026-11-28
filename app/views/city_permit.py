"""Permit helper (RanchoPermit, doc 04 section 6, doc 02 screen S11).

A student feature: coming soon until the RanchoPermit stories (CITY-301 onward) are built.
"""

from app.components.layout import coming_soon, page_header

page_header(
    "Permit helper",
    "Check if your home project may need a City permit",
    ":material/assignment:",
    "city",
)
coming_soon(
    "Permit helper is on the way.",
    'Soon you can ask "Do I need a permit for...?" and get a personal checklist.',
)
