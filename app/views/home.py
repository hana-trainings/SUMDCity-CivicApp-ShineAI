"""Home hub (SMUD-101, doc 02 screen S1): pick a tool fast."""

import streamlit as st

from app.components.layout import data_vintage, safety_strip
from app.config import routes

# (key, title, one-line description, icon, page)
SMUD_TOOLS = [
    (
        "bill",
        "Bill comparison",
        "See how your bill compares with similar homes.",
        ":material/receipt_long:",
        routes.SMUD_BILL,
    ),
    (
        "issue",
        "Report an issue",
        "Report a dark streetlight or power theft by chat.",
        ":material/report:",
        routes.SMUD_ISSUE,
    ),
    (
        "incentives",
        "Incentive finder",
        "Find rebates for EV chargers, heat pumps and more.",
        ":material/savings:",
        routes.SMUD_INCENTIVES,
    ),
    (
        "live",
        "Incentive live search",
        "Search smud.org and get a plain-English answer.",
        ":material/travel_explore:",
        routes.SMUD_INCENTIVES_LIVE,
    ),
    (
        "equipment",
        "Equipment advisor",
        "Save by running appliances outside 5–8 PM.",
        ":material/schedule:",
        routes.SMUD_EQUIPMENT,
    ),
]


def module_card(key: str, title: str, text: str, icon: str, page: str, section: str) -> None:
    with st.container(key=f"card-{section}-{key}"):
        st.markdown(f"### {icon} {title}")
        st.write(text)
        st.page_link(page, label="Open", icon=":material/arrow_forward:")


with st.container(key="hero"):
    st.title("Your civic helper for energy and city services", anchor=False)
    st.write(
        "Ask questions in plain words. Compare your SMUD bill, report a problem safely, "
        "and find rebates that may fit your home."
    )
    st.caption("Educational demo. Not official SMUD or City software.")

safety_strip(routes.SMUD_ISSUE)

st.subheader("SMUD tools", anchor=False)
columns = st.columns(2)
for index, (key, title, text, icon, page) in enumerate(SMUD_TOOLS):
    with columns[index % 2]:
        module_card(key, title, text, icon, page, "smud")

st.subheader("Rancho Cordova", anchor=False)
with st.container(key="card-city-services"):
    st.markdown("### :material/apartment: City services")
    st.write("City of Rancho Cordova services are on the way.")
    st.badge("Coming soon", icon=":material/schedule:", color="gray")

data_vintage()
