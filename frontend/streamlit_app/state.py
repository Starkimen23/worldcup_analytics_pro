"""Session-state helpers for the Streamlit technical MVP."""

from __future__ import annotations

import streamlit as st


def initialize_state() -> None:
    st.session_state.setdefault("team_a", "Brazil")
    st.session_state.setdefault("team_b", "Germany")
    st.session_state.setdefault("random_seed", 42)
