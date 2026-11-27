"""Shared test setup.

Unit tests must run anywhere (your laptop, GitHub Actions) without internet,
keys or a real database. When services are added, put a fake Supabase client
here and store it in st.session_state under CLIENT_SESSION_KEY so that
get_client() returns the fake instead of a real connection.
"""

import pytest
import streamlit as st


@pytest.fixture
def session_state():
    """Give each test a clean st.session_state."""
    st.session_state.clear()
    yield st.session_state
    st.session_state.clear()
