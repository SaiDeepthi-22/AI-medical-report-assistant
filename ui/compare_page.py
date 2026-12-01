import pandas as pd
import streamlit as st

from core import charts, db
from core.compare import STABLE_PCT, compare_reports
from ui.styles import STATUS_STYLE, disclaimer, go, report_label


def render(user: dict) -> None:
    st.title("Compare Reports")
    reports = db.list_reports(user["id"])
    if len(reports) < 2:
        st.info("Upload at least two reports to compare them.")
        if st.button("Upload a report", type="primary"):
            go("Upload Report")
        return
    c1, c2 = st.columns(2)
    a = c1.selectbox("Report A (baseline)", reports, index=min(1, len(reports) - 1),
                     format_func=report_label)
    b = c2.selectbox("Report B", reports, index=0, format_func=report_label)
    if a["id"] == b["id"]:
        st.warning("Choose two different reports.")
        return

    result = compare_reports(db.get_parameters(user["id"], a["id"]),
                             db.get_parameters(user["id"], b["id"]))
    if not result["rows"]:
        st.warning("These reports have no matching test names with the same unit.")
    else:
        df = pd.DataFrame([{
            "Parameter": r["name"], "Unit": r["unit"],
            "Report A": f"{r['value_a']:g}", "Report B": f"{r['value_b']:g}",
            "Change": f"{r['change']:+.4g}",
            "Change %": "-" if r["change_pct"] is None else f"{r['change_pct']:+.1f}%",
            "Direction": r["direction"],
            "Status A": r["status_a"], "Status B": r["status_b"],
        } for r in result["rows"]])
        st.dataframe(df.style.map(lambda v: STATUS_STYLE.get(v, ""), subset=["Status A", "Status B"]),
                     hide_index=True)
        st.caption(f"'Stable' means a change smaller than {STABLE_PCT:g}%. This page only shows "
                   "how values changed; it does not say whether a change is good or bad. "
                   "Please review changes with a healthcare professional.")
        fig = charts.pct_change_fig(result["rows"])
        if fig:
            st.pyplot(fig)
        st.download_button("⬇ Download comparison (CSV)", df.to_csv(index=False),
                           file_name="report_comparison.csv", mime="text/csv")
    if result["unit_mismatch"]:
        st.warning("Not compared because the units differ: " + ", ".join(result["unit_mismatch"]))
    if result["only_a"]:
        st.caption("Only in Report A: " + ", ".join(result["only_a"]))
    if result["only_b"]:
        st.caption("Only in Report B: " + ", ".join(result["only_b"]))
    disclaimer()
