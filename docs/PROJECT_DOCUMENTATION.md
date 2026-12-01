# AI Medical Report Assistant – Project Documentation

*(Fill in your name, roll number, mentor and college on the title page.)*

## 1. Abstract
Medical lab reports are full of abbreviations, units and reference ranges that most people cannot
interpret. The AI Medical Report Assistant extends the earlier AI-Based Medical Report Analyzer into a
multi-user web application. Users upload PDF, image or text reports; the system extracts test values,
units and reference ranges (PDF text, Tesseract OCR), classifies each value as Low, Normal or High
against the range printed in the report, and produces a plain-language explanation using a free
LLM (Google Gemini API or a local Ollama model) or an offline template. A retrieval-based chatbot
answers questions using only the uploaded report. Users can compare two reports, view dashboards and
download a PDF summary. Extracted facts and AI-generated text are kept visibly separate, and the system
never diagnoses or advises on medication.

## 2. Problem statement
Patients receive reports without context, which causes confusion and anxiety. General chatbots may
invent values or give unsafe advice. A safe tool is needed that (a) reads the actual report, (b) does not
invent data, (c) explains in simple language, and (d) clearly states its limits.

## 3. Objectives
1. Secure registration/login with per-user report history.
2. Accurate extraction of values, units and reference ranges from PDF/image/text.
3. Classification using the report's own ranges; transparent fallback otherwise.
4. Plain-language explanations clearly separated from extracted data.
5. A report-grounded chatbot that admits missing information.
6. Report comparison, dashboard and downloadable PDF.
7. Medical-safety guardrails and privacy protection.

## 4. Existing system (original project)
Single-page Streamlit app: CSV login with **plain-text passwords**, upload of PDF/TXT/image, regex
extraction of 13 fixed parameters, **hardcoded reference ranges** (ignoring the report's own), a
midpoint-based "severity score", hardcoded recommendation rules, one bar chart, no history, no
chatbot, no comparison, no PDF export, no real AI model.

## 5. Proposed system
| Existing limitation | Enhancement |
|---|---|
| Plain-text passwords, CSV | PBKDF2-SHA256 salted hashes, SQLite, per-user isolation, login throttling |
| 13 fixed tests | Generic line parser: any test with value + unit/range; alias matching |
| Hardcoded ranges | Report's own range first; labelled default fallback |
| Invented severity score, diet advice | Removed (safety); factual status only |
| No AI | Gemini / Ollama explanation + offline fallback, labelled as AI |
| No chatbot | TF-IDF retrieval + safety-ruled LLM chatbot |
| Single report | History, dashboard, trends, comparison, PDF export |

## 6. System architecture
See `architecture.png` and `ARCHITECTURE.md`.

## 7. Technology stack
Python, Streamlit, SQLite, pdfplumber, Tesseract/pytesseract + Pillow, pandas, matplotlib,
scikit-learn (TF-IDF), ReportLab, requests, python-dotenv; Gemini REST API or Ollama REST API; pytest.

## 8. Modules
| Module | File(s) |
|---|---|
| Authentication | `core/auth.py`, `ui/auth_page.py` |
| Upload & extraction | `core/extraction.py`, `ui/upload.py` |
| Parsing & classification | `core/parser.py`, `core/ranges.py` |
| AI analysis | `core/analysis.py`, `core/llm.py`, `core/prompts.py`, `core/glossary.py` |
| Chatbot | `core/rag.py`, `core/chat.py`, `ui/assistant.py` |
| Comparison | `core/compare.py`, `ui/compare_page.py` |
| Dashboard & history | `ui/dashboard.py`, `ui/history_page.py`, `core/charts.py` |
| PDF export | `core/pdf_export.py` |
| Profile / settings | `ui/profile_page.py` |

## 9. Implementation details
- **Parsing**: each line is scanned for the first number preceded by a test name; a unit is matched
  by regex; the remainder is searched for a range (`a - b`, `< x`, `> x`) and a printed flag.
  Lines are accepted only if they have a unit, a range, or a known test name — so "Age 28" or prose is ignored.
- **Classification**: `value < low` → Low, `value > high` → High (strict for `<`/`>` ranges).
- **Safety**: system prompt forbids diagnosis/prescription; user questions about medication/diagnosis
  trigger an extra note; report text is treated as data (prompt-injection defence); PII lines masked
  before external API calls.
- **Privacy**: original files not stored; all queries filtered by `user_id`; API keys only via `.env`.

## 10. Testing
Automated tests (pytest) and manual test table are in `TESTING.md`. At build time the automated suite
(48 tests) passed in the author's environment; real Gemini/Ollama calls were tested only with mocked
HTTP responses and must be verified with your own key/model.
**Do not quote accuracy percentages unless you measure them** (e.g. on your own labelled set of reports).

## 11. Results and screenshots checklist
Insert screenshots listed in `TESTING.md`. Describe what each shows; report only what you observed.

## 12. Future enhancements
Embeddings + FAISS/ChromaDB retrieval; better table detection for multi-column PDFs; unit conversion;
age/sex-specific ranges; multilingual explanations; persistent login (cookies); MySQL/PostgreSQL;
export of comparison to PDF; role-based doctor view.

## 13. Conclusion
The project turns a basic analyzer into a safer, multi-feature assistant: grounded in the uploaded report,
transparent about what is extracted versus AI-generated, and explicit about its limits.
