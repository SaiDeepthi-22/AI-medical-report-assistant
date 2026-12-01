import streamlit as st

from core import auth


def render() -> None:
    st.markdown("## 🩺 AI Medical Report Assistant")
    st.caption("Upload a lab report, understand it in plain language, and ask questions about it.")
    left, right = st.columns([1.1, 1])
    with right:
        tab_login, tab_signup = st.tabs(["Log in", "Sign up"])
        with tab_login:
            with st.form("login_form"):
                username = st.text_input("Username")
                password = st.text_input("Password", type="password")
                submitted = st.form_submit_button("Log in", type="primary")
            if submitted:
                ok, msg, user = auth.login(username, password)
                if ok:
                    st.session_state["user"] = user
                    st.rerun()
                else:
                    st.error(msg)
        with tab_signup:
            with st.form("signup_form"):
                new_user = st.text_input("Choose a username")
                new_pass = st.text_input("Choose a password", type="password",
                                         help="At least 8 characters, with letters and numbers.")
                confirm = st.text_input("Confirm password", type="password")
                created = st.form_submit_button("Create account", type="primary")
            if created:
                ok, msg = auth.register(new_user, new_pass, confirm)
                (st.success if ok else st.error)(msg)
    with left:
        st.markdown(
            "**What you can do here**\n"
            "- Upload PDF, JPG or PNG lab reports\n"
            "- See every value with its reference range and Low / Normal / High status\n"
            "- Read a plain-language explanation (clearly labelled as AI-generated)\n"
            "- Ask questions about your own report\n"
            "- Compare two reports and download a PDF summary")
        from ui.styles import disclaimer
        disclaimer()
