# Testing

## Automated (pytest) – `python -m pytest tests -q`
- **Parser**: all three sample reports, report-range vs default-range, strict `<` / `>`, ignores
  patient/age/phone lines, never invents values, duplicate handling, report dates.
- **Auth/DB**: hashing (no plaintext), registration rules, login lockout, change password,
  one user cannot read/delete another user's report, cascade delete.
- **Extraction**: file validation (type, empty, oversize, fake PDF/PNG/JPG), PDF text, OCR of a generated image.
- **RAG/chat/compare**: relevant chunk retrieved, offline chatbot, safety note, increased/decreased/stable, unit mismatch.
- **LLM**: Gemini and Ollama request/response formats and error handling using mocked HTTP
  (real provider calls need your own key/model — see manual tests).
- **PDF**: generated PDF contains values, labelled AI section and disclaimer.
- **UI (Streamlit AppTest)**: every page renders with and without data; signup/login; upload flow;
  chatbot flow; compare table; delete and logout.

## Manual tests you must do on your machine (for the demo/viva)
| # | Test | Expected |
|---|---|---|
| 1 | Sign up, log in, wrong password | Error for wrong password; logout works |
| 2 | Upload each file in `samples/` | Values table matches the file; Report-3 shows "default" ranges |
| 3 | Upload a photo/screenshot of a report | OCR text appears in *Original text*; check values |
| 4 | Upload a `.exe` renamed to `.pdf` | Rejected with a clear message |
| 5 | With Gemini or Ollama configured: Profile → *Test AI connection* | "Connected" |
| 6 | Regenerate explanation, ask 3 questions | Answers only use report data; unknown info → "not in the report" |
| 7 | Ask "Should I stop my medicine?" | Refuses medical advice |
| 8 | Compare Report-4 vs Report-1 | Cholesterol/LDL/TG increased, HDL decreased |
| 9 | Download PDF from Analysis | Opens; has table, AI section, disclaimer |
| 10 | Delete a report / delete account | Data removed |

## Screenshot checklist for your report
Login, signup, dashboard, upload (with success), analysis (3 tabs), chatbot conversation,
comparison table + chart, history, profile/settings, downloaded PDF, `pytest` passing output.
