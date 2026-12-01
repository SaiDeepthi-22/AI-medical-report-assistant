# Architecture

![Architecture](architecture.png)

## Flow
1. **Upload** → `extraction.validate_upload` (type, size, file signature) → text from PDF text layer,
   OCR for images / scanned PDFs, or TXT.
2. **Parse** → `parser.parse_report` finds lines of the form *name – value – unit – reference range*.
   Only values present in the text are produced. Report range wins; otherwise a labelled default.
3. **Classify** → Low / Normal / High by comparing value and range (`<200` is treated as strict).
4. **Explain** → `analysis.generate_summary` calls the LLM (names/IDs masked) or builds a deterministic
   offline template. Stored separately (`reports.summary`, `summary_source`) from extracted values (`parameters`).
5. **Chat** → `rag.retrieve` (TF-IDF top-4 passages) + all extracted values → LLM with safety rules
   (`prompts.SYSTEM_RULES`). Report text is treated as data, not instructions.
6. **Compare / charts / PDF** read only from the database, always filtered by `user_id`.

## Database (SQLite)
- `users(id, username, password_hash, created_at)`
- `reports(id, user_id→users, filename, file_type, uploaded_at, report_date, raw_text, summary, summary_source, warnings)`
- `parameters(id, report_id→reports, name, key, value, unit, ref_low, ref_high, low_strict, high_strict, range_source, reported_flag, status, raw_line)`
- `chat_messages(id, report_id→reports, role, content, sources, created_at)`
Foreign keys cascade on delete.

## Design decisions
| Decision | Reason |
|---|---|
| Keep Streamlit, no FastAPI | Existing project is Streamlit; a second server adds complexity without adding a requirement |
| SQLite instead of MySQL | Zero setup for a demo; all SQL is in `core/db.py`, so it can be ported |
| TF-IDF instead of embeddings + FAISS/Chroma | One report is a few KB; avoids heavy model downloads. `rag.build_chunks/retrieve` is the only interface to replace |
| LLM via plain HTTP | No SDK lock-in; Gemini and Ollama behind one `complete()` function |
| Original file not stored | Privacy: only extracted text/values are kept |
