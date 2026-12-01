import re

import pandas as pd
import streamlit as st

from core import charts, db
from core.analysis import out_of_range, range_text, value_text
from ui.styles import disclaimer, go, report_label


def _snippet(summary: str | None, n: int = 160) -> str:
    text = re.sub(r"[#*_`>-]", "", summary or "").replace("\n", " ").strip()
    text = re.sub(r"\s+", " ", text)
    return text[:n] + ("..." if len(text) > n else "")


def render(user: dict) -> None:
    st.title("Health Dashboard")
    reports = db.list_reports(user["id"])
    if not reports:
        st.info("You have no reports yet. Upload your first report to see your dashboard.")
        if st.button("Upload a report", type="primary"):
            go("Upload Report")
        disclaimer()
        return

    latest = reports[0]
    latest_params = db.get_parameters(user["id"], latest["id"])
    st.caption(f"Latest report: {report_label(latest)}")
    c1, c2, c3 = st.columns(3)
    c1.metric("Reports", len(reports))
    c2.metric("Values in latest report", latest["n_params"])
    c3.metric("Outside range (latest)", latest["n_abnormal"])

    left, right = st.columns([1, 1])
    with left:
        st.subheader("Values outside range - latest report")
        out = out_of_range(latest_params)
        if out:
            for p in out:
                st.markdown(f"**{p['name']}** - {value_text(p)} - **{p['status']}** "
                            f"(reference {range_text(p)})")
        else:
            st.success("No values outside the reference ranges that could be compared.")
        if st.button("Open full analysis"):
            st.session_state["current_report_id"] = latest["id"]
            go("Report Analysis")
    with right:
        fig = charts.status_counts_fig(latest_params)
        st.pyplot(fig)

    if len(reports) > 1:
        st.subheader("History at a glance")
        col, _ = st.columns([3, 2])
        col.pyplot(charts.abnormal_per_report_fig(reports))

    # trends for tests that appear in 2+ reports with the same unit
    rows = db.all_user_parameters(user["id"])
    df = pd.DataFrame(rows)
    if not df.empty:
        df["unit"] = df["unit"].fillna("")
        groups = {k: g for k, g in df.groupby(["key", "unit"]) if g["report_id"].nunique() >= 2}
        if groups:
            st.subheader("Trend for a single test")
            labels = {f"{g.iloc[-1]['name']} ({k[1] or 'no unit'})": k for k, g in groups.items()}
            choice = st.selectbox("Test", list(labels))
            g = groups[labels[choice]]
            fig = charts.trend_fig(g.to_dict("records"), g.iloc[-1]["name"], labels[choice][1])
            col, _ = st.columns([3, 2])
            col.pyplot(fig)

    st.subheader("Recent reports")
    for r in reports[:5]:
        with st.container(border=True):
            st.markdown(f"**{report_label(r)}** - {r['n_params']} values, "
                        f"{r['n_abnormal']} outside range")
            st.caption(_snippet(r["summary"]))
    disclaimer()
