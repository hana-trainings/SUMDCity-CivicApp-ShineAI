"""Demo receipt for a saved City request (CITY-005, doc 02 section 5 "City receipt").

    city_receipt(case_id, [("Department", "Public Works")], city_cases.connect_url())

Same look as the SMUD case receipt (green card, styled by key in style.py).
"""

from html import escape

import streamlit as st

# doc 04 section 3.4 / doc 02 section 9.3: every City receipt says the number is not real.
CITY_RECEIPT_DISCLAIMER = (
    "This is not a real City number. Your request was saved on this computer for the demo "
    "and was **not** sent to the City. To report it for real, use Rancho Cordova Connect."
)


def _row(label: str, value: str) -> str:
    return f'<p class="ca-row-label">{escape(label)}</p><p class="ca-row-value">{escape(value)}</p>'


def city_receipt(case_id: str, lines: list[tuple[str, str]], link_url: str | None = None) -> None:
    """Draw the receipt: demo reference number, label/value rows, Connect link, disclaimer.

    lines: (label, value) pairs such as ("Department", "Public Works"); values are escaped.
    link_url: the Rancho Cordova Connect URL (city_cases.connect_url()).
    """
    with st.container(key="city_receipt"):
        st.markdown(":material/check_circle: **Request saved**")
        rows = "".join(_row(label, value) for label, value in lines)
        st.html(
            '<p class="ca-row-label">Demo reference number</p>'
            f'<p class="ca-mono">{escape(case_id)}</p>' + rows
        )
        if link_url:
            st.link_button("Rancho Cordova Connect", link_url, icon=":material/open_in_new:")
        st.caption(CITY_RECEIPT_DISCLAIMER)
