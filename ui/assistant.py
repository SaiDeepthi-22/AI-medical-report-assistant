import streamlit as st

from core import chat, db, llm
from ui.analysis_page import pick_report
from ui.styles import disclaimer


def _ask(user: dict, report_id: int, params: list[dict], raw_text: str, question: str) -> None:
    history = db.get_chat_messages(user["id"], report_id)
    db.add_chat_message(user["id"], report_id, "user", question)
    with st.spinner("Thinking..."):
        result = chat.answer_question(question, params, raw_text, history)
    db.add_chat_message(user["id"], report_id, "assistant", result["answer"], result["sources"])


def render(user: dict) -> None:
    st.title("AI Medical Assistant")
    chosen, _ = pick_report(user, key="assistant_pick")
    if not chosen:
        return
    report = db.get_report(user["id"], chosen["id"])
    params = db.get_parameters(user["id"], chosen["id"])

    status = llm.provider_status()
    if status["configured"]:
        st.caption(f"Answers come from your report only. Model: {status['provider']} / {status['model']}.")
    else:
        st.warning("No AI model is configured, so I can only show the passages of your report that "
                   "match your question. Set up Gemini or Ollama in .env for full answers.")

    pending = None
    cols = st.columns(3)
    starters = ["Summarize my report", "Which values are outside the reference range?",
                "Explain the tests in simple words"]
    for col, text in zip(cols, starters):
        if col.button(text, key=f"starter_{text}"):
            pending = text

    messages = db.get_chat_messages(user["id"], report["id"])
    for m in messages:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
            if m["role"] == "assistant" and m["sources"]:
                with st.expander("Report passages used"):
                    for s in m["sources"]:
                        st.caption(s)

    typed = st.chat_input("Ask a question about this report...")
    question = typed or pending
    if question:
        _ask(user, report["id"], params, report["raw_text"], question.strip()[:1000])
        st.rerun()

    if messages and st.button("Clear this conversation"):
        db.clear_chat(user["id"], report["id"])
        st.rerun()
    disclaimer()
