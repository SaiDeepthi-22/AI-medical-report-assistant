"""Report-grounded chatbot: retrieval + safety guard + LLM (or retrieval-only offline mode)."""
from __future__ import annotations

import re

from . import llm
from .analysis import params_context
from .prompts import SYSTEM_RULES, mask_pii
from .rag import build_chunks, retrieve

_UNSAFE = re.compile(
    r"\b(prescrib\w*|dosage|dose|stop taking|should i take|which (?:medicine|medication|drug)|"
    r"what (?:disease|condition) do i have|diagnos\w*|am i (?:sick|dying)|cure)\b", re.I)

SAFETY_NOTE = ("\n\n_I can't diagnose conditions or advise on medicines or doses. "
               "Please ask a qualified healthcare professional about that._")


def needs_safety_note(question: str) -> bool:
    return bool(_UNSAFE.search(question))


def _history_messages(history: list[dict], max_messages: int = 6) -> list[dict]:
    msgs = [{"role": m["role"], "content": m["content"]} for m in history][-max_messages:]
    while msgs and msgs[0]["role"] != "user":
        msgs.pop(0)
    return msgs


def answer_question(question: str, params: list[dict], raw_text: str,
                    history: list[dict]) -> dict:
    """Return {'answer': str, 'sources': [str], 'mode': 'llm'|'offline'|'error'}."""
    chunks = build_chunks(params, raw_text)
    hits = retrieve(question, chunks, k=4)
    sources = [c for _, c in hits]
    note = SAFETY_NOTE if needs_safety_note(question) else ""

    if not llm.is_available():
        if sources:
            body = ("No AI model is configured, so I can't write an explanation. "
                    "These are the passages of your report most related to your question:\n\n"
                    + "\n".join(f"- {s}" for s in sources))
        else:
            body = ("No AI model is configured, and I could not find anything related to your "
                    "question in the report.")
        return {"answer": body + note, "sources": sources, "mode": "offline"}

    context = (f"REPORT CONTEXT\nExtracted values:\n{params_context(params)}\n\n"
               "Most relevant passages (identifiers hidden):\n"
               + ("\n".join(f"- {mask_pii(s)}" for s in sources) or "(none found)"))
    messages = _history_messages(history) + [
        {"role": "user", "content": f"{context}\n\nQUESTION: {question}"}]
    try:
        answer = llm.complete(SYSTEM_RULES, messages, max_tokens=1024)
        return {"answer": answer + note, "sources": sources, "mode": "llm"}
    except llm.LLMError as exc:
        return {"answer": f"Sorry, the AI model could not answer: {exc}", "sources": sources,
                "mode": "error"}
