import streamlit as st

from core import config, db, extraction, llm
from core.analysis import analyze_text, generate_summary
from ui.styles import disclaimer, go


def render(user: dict) -> None:
    st.title("Upload a Medical Report")
    st.caption(f"PDF, JPG, PNG or TXT - up to {config.max_upload_mb()} MB. "
               "The original file is not stored; only the extracted text and values are saved.")

    status = llm.provider_status()
    if status["provider"] == "gemini" and status["configured"]:
        st.warning("AI explanations use the Gemini API: report text is sent to Google with names, "
                   "IDs, phone numbers and e-mail addresses hidden. Use Ollama to keep everything "
                   "on your computer.")
    elif status["provider"] == "ollama":
        st.info("AI model: local Ollama - your report text stays on your computer.")
    else:
        st.info("No AI model configured. You will get an offline summary; set up Gemini or Ollama "
                "in the .env file for full explanations and the chatbot.")

    file = st.file_uploader("Choose a report", type=["pdf", "png", "jpg", "jpeg", "txt"])
    use_ai = st.checkbox("Generate the AI explanation now", value=llm.is_available(),
                         disabled=not llm.is_available())
    if not st.button("Analyze report", type="primary", disabled=file is None):
        disclaimer()
        return

    data = file.getvalue()
    with st.status("Analyzing your report...", expanded=True) as box:
        try:
            st.write("Checking and reading the file...")
            text, file_type, method = extraction.extract_text(file.name, data)
            st.write(f"Text extracted ({method}).")
            st.write("Finding test values and reference ranges...")
            result = analyze_text(text)
        except extraction.ExtractionError as exc:
            box.update(label="Could not read the file", state="error")
            st.error(str(exc))
            return
        params = result["parameters"]
        if not params:
            box.update(label="No test values found", state="error")
            st.error("No lab values could be recognised in this file. Check the extracted text "
                     "below; for photos, use a sharp, well-lit image.")
            with st.expander("Extracted text"):
                st.text(text[:5000])
            return
        st.write(f"Found {len(params)} values.")
        if use_ai:
            st.write("Writing the explanation...")
            summary, source = generate_summary(params, text)
        else:
            from core.analysis import build_template_summary
            summary, source = build_template_summary(params), "offline-template"
        report_id = db.add_report(user["id"], file.name, file_type, text, result["report_date"],
                                  summary, source, result["warnings"], params)
        box.update(label="Analysis complete", state="complete")
    st.success(f"Saved. {len(params)} values found.")
    st.session_state["current_report_id"] = report_id
    go("Report Analysis")
