import streamlit as st

from core import db
from core.pdf_export import build_pdf
from ui.styles import disclaimer, go, report_label


def render(user: dict) -> None:
    st.title("Report History")
    reports = db.list_reports(user["id"])
    if not reports:
        st.info("No reports yet.")
        if st.button("Upload a report", type="primary"):
            go("Upload Report")
        return
    for r in reports:
        with st.container(border=True):
            st.markdown(f"**{report_label(r)}**")
            st.caption(f"{r['n_params']} values - {r['n_abnormal']} outside range - "
                       f"uploaded {r['uploaded_at'][:10]}")
            c1, c2, c3, c4 = st.columns([1, 1, 1, 1.4])
            if c1.button("Open", key=f"open_{r['id']}"):
                st.session_state["current_report_id"] = r["id"]
                go("Report Analysis")
            if c2.button("Ask assistant", key=f"chat_{r['id']}"):
                st.session_state["current_report_id"] = r["id"]
                go("AI Assistant")
            if c3.button("Prepare PDF", key=f"pdfprep_{r['id']}"):
                full = db.get_report(user["id"], r["id"])
                st.session_state[f"pdf_{r['id']}"] = build_pdf(
                    full, db.get_parameters(user["id"], r["id"]))
            if f"pdf_{r['id']}" in st.session_state:
                c3.download_button("⬇ Download", st.session_state[f"pdf_{r['id']}"],
                                   file_name=f"report_summary_{r['id']}.pdf",
                                   mime="application/pdf", key=f"pdfdl_{r['id']}")
            confirm = c4.checkbox("Confirm delete", key=f"confirm_{r['id']}")
            if c4.button("Delete", key=f"del_{r['id']}", disabled=not confirm):
                db.delete_report(user["id"], r["id"])
                st.session_state.pop("current_report_id", None)
                st.rerun()
    disclaimer()
