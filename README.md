# 🩺 AI Medical Report Assistant

Upload a lab report (PDF / JPG / PNG / TXT), see every value with its reference range and
**Low / Normal / High** status, read a plain-language explanation (clearly labelled as AI-generated),
ask questions about your own report, compare two reports, and download a PDF summary.

> Educational project. It does **not** diagnose, prescribe, or give medical advice.

Enhanced from the original **AI-Based Medical Report Analyzer** (Streamlit + Tesseract + regex).

## Features
| Area | What it does |
|---|---|
| Authentication | Sign up / log in / log out, PBKDF2-SHA256 salted password hashing, login throttling, per-user data |
| Upload | PDF (text or scanned), JPG, PNG, TXT; size/type/signature validation; status messages |
| Extraction | pdfplumber, Tesseract OCR (with preprocessing), parser for name / value / unit / reference range |
| Analysis | Uses **the report's own reference range**; generic default range only as a labelled fallback |
| AI explanation | Gemini (free-tier key) or Ollama (local); offline template if none; separate from extracted data |
| Chatbot | Answers only from your report (TF-IDF retrieval + safety rules); says when information is missing |
| Compare | Two reports side by side: increased / decreased / stable, no good/bad judgement |
| Dashboard / History | Metrics, charts, trends per test, summaries, delete reports |
| PDF export | Extracted values, ranges, AI explanation (labelled) and disclaimer |

## 1. Install (Windows, step by step)
1. Install **Python 3.10 – 3.12** from python.org (tick *Add Python to PATH*).
2. Install **Tesseract OCR** (needed only for photos / scanned PDFs): download the Windows installer from
   the UB Mannheim page linked at https://github.com/tesseract-ocr/tesseract#installing-tesseract ,
   keep the default folder `C:\Program Files\Tesseract-OCR`.
   (Linux: `sudo apt install tesseract-ocr`, macOS: `brew install tesseract`.)
3. Open a terminal **inside this project folder** and run:
```bash
python -m venv venv
venv\Scripts\activate          # Windows   (Linux/macOS: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env         # Linux/macOS: cp .env.example .env
```

## 2. Choose an AI model (edit `.env`)
The app works without any AI model (offline summary, chatbot shows matching report passages).
For full explanations and answers pick **one**:

**Option A – Gemini free API key**
1. Go to https://aistudio.google.com/apikey and create an API key (Google account needed).
2. In `.env` set:
```
LLM_PROVIDER=gemini
GEMINI_API_KEY=paste_your_key_here
```
Free-tier limits and model names change over time. The app retries once and then automatically tries
the models in `GEMINI_FALLBACK_MODELS` if Google answers "high demand" (503) or "model not found" (404).
To see which models your key can use: *Profile & Settings → Show Gemini models my key can use*, then put a
listed name in `GEMINI_MODEL`.
Privacy: report text is sent to Google (names, IDs, phone, e-mail are masked first).

**Option B – Ollama (fully local, no key)**
1. Install Ollama from https://ollama.com
2. Run `ollama pull llama3.2` (small model; use a bigger one if your PC has the RAM).
3. In `.env` set `LLM_PROVIDER=ollama` (and `OLLAMA_MODEL=` if you pulled a different model).
Keep Ollama running while you use the app. Small local models make more mistakes — always read the
extracted values table, which does not depend on the AI.

## 3. Run
```bash
python -m streamlit run app.py
```
Open http://localhost:8501 → *Sign up* → log in → *Upload Report*.
Try the files in `samples/`. Upload both `Report-4 Earlier Lipid Profile.txt` and
`Report-1 Lipid_Profile_Report.pdf` to try *Compare Reports*.

## 4. Tests
```bash
pip install -r requirements-dev.txt
python -m pytest tests -q
```

## Project structure
```
app.py                  entry point + sidebar navigation
core/                   logic (no UI): config, db, auth, extraction, parser, ranges, glossary,
                        analysis, llm, prompts, rag, chat, compare, charts, pdf_export
ui/                     one file per page
tests/                  pytest: parser, auth, db isolation, OCR, LLM (mocked), PDF, UI (AppTest)
samples/                example reports
docs/                   architecture, project documentation, viva Q&A, testing, deployment
data/                   SQLite database is created here (git-ignored)
```
`core/ranges.py` keeps the reference ranges of your original analyzer, now used only as a labelled
fallback when a report prints no range.

## Troubleshooting
| Message | Meaning / fix |
|---|---|
| "Gemini servers are busy (high demand)" | Google's temporary 503. Wait a minute, try again, or set other models in `GEMINI_MODEL` / `GEMINI_FALLBACK_MODELS`. The offline summary still works. |
| "Gemini model not found" | Model name unavailable for your key: use the Profile page button to list valid names. |
| "API key not valid" | Wrong/old key: create a new one in AI Studio and update `.env` / Render / Codespaces secret. |
| "rate/quota limit reached" | Free-tier limit; wait, or switch model. |

## Known limitations (be honest in your viva)
- Parsing is rule-based: unusual layouts, multi-column tables, or poor OCR can be missed — the
  *Original text* tab lets you check what was read. Comparison operators like `<0.5` results are skipped.
- TF-IDF retrieval is used instead of embeddings + a vector DB (see docs/ARCHITECTURE.md for why and how to swap).
- Logging in resets when the browser tab is refreshed (Streamlit session state).
- SQLite file storage; on free cloud hosts the disk may be wiped on restart.
- AI output can be wrong. The app labels it, never mixes it into the extracted table, and tells users to consult a professional.
