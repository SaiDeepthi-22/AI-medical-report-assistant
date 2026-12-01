"""AI Medical Report Assistant - Streamlit entry point.  Run:  python -m streamlit run app.py"""
import streamlit as st

from core import db
from ui import (analysis_page, assistant, auth_page, compare_page, dashboard, history_page,
                profile_page, styles, upload)

st.set_page_config(page_title="AI Medical Report Assistant", page_icon="🩺", layout="wide")
db.init_db()
styles.inject_css()

PAGES = {
    "Dashboard": dashboard.render,
    "Upload Report": upload.render,
    "Report Analysis": analysis_page.render,
    "AI Assistant": assistant.render,
    "Compare Reports": compare_page.render,
    "Report History": history_page.render,
    "Profile & Settings": profile_page.render,
}

user = st.session_state.get("user")
if not user:
    auth_page.render()
    st.stop()

if st.session_state.get("nav_request") in PAGES:
    st.session_state["nav"] = st.session_state.pop("nav_request")

with st.sidebar:
    st.markdown("### 🩺 Report Assistant")
    st.caption(f"Signed in as **{user['username']}**")
    page = st.radio("Navigation", list(PAGES), key="nav", label_visibility="collapsed")
    st.divider()
    if st.button("Log out"):
        st.session_state.clear()
        st.rerun()

PAGES[page](user)
