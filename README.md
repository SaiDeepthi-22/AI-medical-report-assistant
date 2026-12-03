# 🩺 AI Medical Report Assistant

Upload a lab report (PDF / JPG / PNG / TXT), see every value with its reference range and
**Low / Normal / High** status, read a plain-language explanation (clearly labelled as AI-generated),
ask questions about your own report, compare two reports, and download a PDF summary.

> **Educational project.** It does **not** diagnose, prescribe, or give medical advice.
> Reference ranges vary between laboratories. Always consult a qualified healthcare professional.

Enhanced from the original **AI-Based Medical Report Analyzer** (Streamlit + Tesseract + regex).

| | |
|---|---|
| **Live demo** | https://ai-medical-report-assistant-omrv.onrender.com/ (free plan: may take about a minute to wake up) |
| **Source code** | https://github.com/SaiDeepthi-22/ai-medical-report-assistant |
| **Demo video** | https://drive.google.com/file/d/1zB_NbbWsrHYY57zWpa_U4pf-cJXq54b6/view?usp=sharing |
| **Architecture diagram** | [docs/architecture.png](docs/architecture.png) |
| **Documentation** | [docs/PROJECT_DOCUMENTATION.md](docs/PROJECT_DOCUMENTATION.md) |

## Features
| Area | What it does |
|---|---|
| Authentication | Sign up / log in / log out, PBKDF2-SHA256 salted password hashing, login throttling, per-user data |
| Upload | PDF (text or scanned), JPG, PNG, TXT; size/type/signature validation; status messages |
| Extraction | pdfplumber, Tesseract OCR (with preprocessing), parser for name / value / unit / reference range |
| Analysis | Uses **the report's own reference range**; a generic default range is used only as a labelled fallback |
| AI explanation | Gemini (free-tier key) or Ollama (local); offline template if none; kept separate from extracted data |
| Chatbot | Answers only from your report (TF-IDF retrieval + safety rules); says when information is missing |
| Compare | Two reports side by side: increased / decreased / stable, with no good/bad judgement |
| Dashboard / History | Metrics, charts, trends per test, summaries, delete reports |
| PDF export | Extracted values, ranges, AI explanation (labelled) and disclaimer |

## Screenshots / Results
All screenshots use the sample reports in `samples/` (no real patient data).

### Health dashboard
<img src="docs/screenshots/01-dashboard.png" width="800">

### Report analysis: extracted values
Read from the report, with its own reference ranges and Low / Normal / High status.

<img src="docs/screenshots/02-analysis-values.png" width="800">

### Report analysis: AI explanation
Clearly labelled as AI-generated and kept separate from the extracted data.

<img src="docs/screenshots/03-ai-explanation.png" width="800">

### AI medical assistant
Answers only from the uploaded report and refuses diagnosis or medication advice.

<img src="docs/screenshots/04-assistant-chat.png" width="800">

### Compare two reports
<img src="docs/screenshots/05-compare.png" width="800">

## How the AI model is chosen
All three options live in the same code (`core/llm.py`). **One setting, `LLM_PROVIDER`, picks which one runs.**
You never need to comment or uncomment code.

| Where you run it | `LLM_PROVIDER` | Also needed |
|---|---|---|
| Render (live site) | `gemini` | `GEMINI_API_KEY` |
| GitHub Codespaces | `gemini` | `GEMINI_API_KEY` |
| Your own computer with Ollama | `ollama` | Ollama installed and a model pulled |
| No AI (offline mode) | `none` | nothing |

Ollama needs a computer with enough memory, so it **cannot** run on Render's free plan.
Use Gemini for the live deployment.

### Environment variables
| Variable | Required? | Meaning |
|---|---|---|
| `LLM_PROVIDER` | yes | `gemini`, `ollama` or `none` (default `none`) |
| `GEMINI_API_KEY` | for Gemini | Your key from https://aistudio.google.com/apikey |
| `GEMINI_MODEL` | no | Default `gemini-flash-latest` |
| `GEMINI_FALLBACK_MODELS` | no | Comma-separated backups used when the main model is busy (503) or missing (404) |
| `OLLAMA_HOST`, `OLLAMA_MODEL` | for Ollama | Defaults `http://localhost:11434` and `llama3.2` |
| `TESSERACT_CMD` | no | Windows only, if Tesseract is not found automatically |
| `MAX_UPLOAD_MB`, `LLM_TIMEOUT_SECONDS` | no | Upload size limit (default 10) and AI timeout (default 120) |

`.env.example` is a **template with no secrets**. The real `.env` file is git-ignored and must
never be committed.

## Run in GitHub Codespaces (recommended)
1. Open the repository on GitHub → **Code → Codespaces → Create codespace on main**.
2. Add your settings as **Codespaces secrets** (GitHub → profile → Settings → Codespaces → Secrets):
   `LLM_PROVIDER = gemini` and `GEMINI_API_KEY = your key`, allowed for this repository.
   Restart the Codespace after adding or changing a secret.
3. In the terminal:
```bash
pip install -r requirements.txt
sudo apt-get update && sudo apt-get install -y tesseract-ocr   # only needed for photo/scan OCR
python -m streamlit run app.py
```
4. Open the forwarded port 8501, then **Sign up → log in → Upload Report**.

Check that your settings arrived (prints True/False, never the key):
```bash
python -c "import os; print(os.getenv('LLM_PROVIDER'), bool(os.getenv('GEMINI_API_KEY')))"
```

## Run on your own computer (Windows)
1. Install **Python 3.10 – 3.12** from python.org (tick *Add Python to PATH*).
2. Install **Tesseract OCR** (only for photos / scanned PDFs) from the UB Mannheim Windows build
   linked at https://github.com/tesseract-ocr/tesseract#installing-tesseract and keep the default folder.
   (Linux: `sudo apt install tesseract-ocr`, macOS: `brew install tesseract`.)
3. In a terminal inside the project folder:
```bash
python -m venv venv
venv\Scripts\activate          # Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env         # Linux/macOS: cp .env.example .env
```
4. Edit `.env` and choose one AI option:

   **Gemini (free-tier key):** create a key at https://aistudio.google.com/apikey, then set
   `LLM_PROVIDER=gemini` and `GEMINI_API_KEY=your_key`.

   **Ollama (fully local):** install from https://ollama.com, run `ollama pull llama3.2`, then set
   `LLM_PROVIDER=ollama`. Keep Ollama running. Small local models make more mistakes, so always
   check the extracted values table, which does not depend on the AI.

5. Run:
```bash
python -m streamlit run app.py
```
Try the files in `samples/`. Upload both `Report-4 Earlier Lipid Profile.txt` and
`Report-1 Lipid_Profile_Report.pdf` to try *Compare Reports*.

## Deploy on Render
1. Push your latest code to GitHub (`git add .`, `git commit -m "message"`, `git push`).
2. On render.com sign in with GitHub → **New + → Web Service** → select this repository.
3. Settings:

| Setting | Value |
|---|---|
| Branch | `main` |
| Language / Runtime | **Docker** (the `Dockerfile` installs Tesseract) |
| Instance type | Free |
| Start command | leave empty (the Dockerfile starts the app and uses Render's `PORT`) |

4. Under **Environment**, add `LLM_PROVIDER = gemini` and `GEMINI_API_KEY = your key`.
   Keys are stored in Render, **not** in GitHub. Codespaces secrets do not carry over to Render.
5. Click **Create Web Service**, watch the **Logs**, and open the URL when it is live.
6. Open **Profile & Settings → Test AI connection** to confirm the AI works.

**Updating later:** edit in Codespaces → test → `git add .` → `git commit -m "..."` → `git push`.
Render redeploys automatically. Never delete and recreate the service.
Without Docker, use the Python runtime with build command `pip install -r requirements.txt` and start
command `streamlit run app.py --server.port $PORT --server.address 0.0.0.0` (OCR for photos will not work).

**Free-plan notes:** the service sleeps after about 15 minutes of no visits, and the free disk is
temporary, so accounts and reports may disappear after a restart or redeploy. Create a fresh account
and upload the samples shortly before a demo. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Troubleshooting
| Message | Meaning / fix |
|---|---|
| "No AI model is configured…" | The app cannot see your settings. Open **Profile & Settings** to see why, then set `LLM_PROVIDER=gemini` and `GEMINI_API_KEY` in the **Environment** tab on Render (or in Codespaces secrets / your `.env`). `.env` is never uploaded to GitHub, so Render does not read it. Names must match exactly, with no quotes or spaces. |
| "Gemini servers are busy (high demand)" | Google's temporary 503. The app retries and tries backup models; wait a minute and try again. The offline summary still works. |
| "Gemini model not found" | Open **Profile → Show Gemini models my key can use** and put a listed name in `GEMINI_MODEL`. |
| "API key not valid" | Create a new key in AI Studio and update it in Render / Codespaces / `.env`. |
| "rate/quota limit reached" | Free-tier limit: wait, or switch model. |
| "Tesseract OCR is not installed" | Install Tesseract (see above). PDFs with selectable text and TXT files work without it. |

## Security and privacy
- Never commit `.env` or paste your API key into any file, chat or screenshot. If a key was ever committed,
  create a new key in AI Studio and delete the old one (deleting the file does not remove it from Git history).
- Passwords are stored only as salted PBKDF2-SHA256 hashes.
- Every database query is limited to the logged-in user's own data.
- Original uploaded files are not stored; only extracted text, values and chat messages are kept.
- With Gemini, report text is sent to Google after names, IDs, phone numbers and e-mail addresses are masked.
  Ollama keeps everything on your computer.

## Tests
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
Dockerfile, packages.txt  deployment files (Render / Hugging Face Spaces)
data/                   SQLite database is created here (git-ignored)
```
`core/ranges.py` keeps the reference ranges of the original analyzer, now used only as a labelled
fallback when a report prints no range.


## Known limitations
- Parsing is rule-based: unusual layouts, multi-column tables, or poor OCR can be missed. The
  *Original text* tab lets you check what was read. Results written as `<0.5` are skipped.
- TF-IDF retrieval is used instead of embeddings + a vector database (see `docs/ARCHITECTURE.md`).
- Logging in resets when the browser tab is refreshed (Streamlit session state).
- SQLite file storage; on free cloud hosts the disk may be wiped on restart.
- AI output can be wrong. The app labels it, never mixes it into the extracted table, and tells users
  to consult a professional.