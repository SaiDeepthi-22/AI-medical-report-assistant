import streamlit as st

from core import auth, config, db, llm
from ui.styles import disclaimer


def render(user: dict) -> None:
    st.title("Profile & Settings")
    st.markdown(f"**Username:** {user['username']}  \n**Member since:** {user['created_at'][:10]}  \n"
                f"**Reports saved:** {len(db.list_reports(user['id']))}")

    st.subheader("AI model")
    status = llm.provider_status()
    st.write(f"Provider: **{status['provider']}** {('- model: ' + status['model']) if status['model'] else ''}")
    st.caption(status["detail"] + " Change these in the .env file, then restart the app.")
    if status["configured"] and st.button("Test AI connection"):
        with st.spinner("Contacting the model..."):
            ok, msg = llm.test_connection()
        (st.success if ok else st.error)(msg)
    if status["provider"] == "gemini" and status["configured"]:
        if st.button("Show Gemini models my key can use"):
            try:
                st.code("\n".join(llm.list_gemini_models()) or "(none returned)")
                st.caption("Copy one name into GEMINI_MODEL (and others into GEMINI_FALLBACK_MODELS).")
            except llm.LLMError as exc:
                st.error(str(exc))

    st.subheader("Change password")
    with st.form("pw_form", clear_on_submit=True):
        cur = st.text_input("Current password", type="password")
        new = st.text_input("New password", type="password")
        conf = st.text_input("Confirm new password", type="password")
        if st.form_submit_button("Update password"):
            ok, msg = auth.change_password(user["id"], cur, new, conf)
            (st.success if ok else st.error)(msg)

    st.subheader("Your data")
    st.caption("Original files are never stored. Extracted text, values and chat messages are kept "
               f"in a local database ({config.db_path().name}) on the machine running this app.")
    with st.expander("Delete data"):
        if st.checkbox("I understand this cannot be undone", key="del_ack"):
            if st.button("Delete all my reports"):
                db.delete_all_reports(user["id"])
                st.session_state.pop("current_report_id", None)
                st.success("All reports deleted.")
            if st.button("Delete my account and all data", type="primary"):
                db.delete_user(user["id"])
                st.session_state.clear()
                st.rerun()
    disclaimer()
