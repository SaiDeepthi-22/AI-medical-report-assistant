"""Small shared UI helpers: CSS, status colouring, navigation."""
import pandas as pd
import streamlit as st

CSS = """
<style>
.block-container {padding-top: 2rem; max-width: 1150px;}
h1, h2, h3 {color: #0B4F58;}
div[data-testid="stMetric"] {background: #FFFFFF; border: 1px solid #D5E5E8; border-radius: 12px;
    padding: 14px 16px; box-shadow: 0 1px 3px rgba(14,124,134,.08);}
section[data-testid="stSidebar"] {border-right: 1px solid #D5E5E8;}
.badge {display:inline-block; padding:2px 10px; border-radius:999px; font-size:.8rem; font-weight:600;}
.ai-label {background:#EAF4FF; border-left:4px solid #3182CE; padding:8px 12px; border-radius:6px;
    font-size:.9rem; margin-bottom:.6rem;}
.src-label {background:#F0FAF5; border-left:4px solid #2E9E83; padding:8px 12px; border-radius:6px;
    font-size:.9rem; margin-bottom:.6rem;}
.disclaimer {background:#FFF7E6; border-left:4px solid #E8A33D; padding:8px 12px; border-radius:6px;
    font-size:.82rem; color:#5F4A1E;}
</style>
"""

STATUS_STYLE = {
    "Low": "background-color:#FDF1DC;color:#8A5A00;font-weight:600",
    "High": "background-color:#FBE3E3;color:#A02020;font-weight:600",
    "Normal": "background-color:#E3F5EE;color:#1E6F55;font-weight:600",
    "No range": "background-color:#ECEFF1;color:#4A5568;font-weight:600",
}


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def style_status(df: pd.DataFrame, column: str = "Status"):
    return df.style.map(lambda v: STATUS_STYLE.get(v, ""), subset=[column])


def disclaimer() -> None:
    from core.prompts import DISCLAIMER
    st.markdown(f'<div class="disclaimer"><b>Medical disclaimer.</b> {DISCLAIMER}</div>',
                unsafe_allow_html=True)


def go(page: str) -> None:
    """Navigate to another page on the next run."""
    st.session_state["nav_request"] = page
    st.rerun()


def report_label(r: dict) -> str:
    when = r.get("report_date") or r["uploaded_at"][:10]
    return f"{when} - {r['filename']} (#{r['id']})"
