# Deployment (not tested by the author - follow and verify)

Ollama needs a local machine, so for a public live URL use **Gemini** (set `GEMINI_API_KEY` as a secret).

## Hugging Face Spaces (Streamlit or Docker SDK)
1. Create a Space → SDK *Streamlit* (or *Docker* using the included `Dockerfile`, port 8501 / app_port).
2. Push this repository. `packages.txt` installs Tesseract for the Streamlit SDK.
3. Space *Settings → Variables and secrets*: add `LLM_PROVIDER=gemini` and secret `GEMINI_API_KEY`.

## Render (Docker)
1. New *Web Service* from your GitHub repo, runtime *Docker*.
2. Environment: `LLM_PROVIDER=gemini`, `GEMINI_API_KEY=...`.
3. Free instances can have an ephemeral disk: the SQLite database may reset on restart. That is acceptable for a demo; use a persistent disk or an external database for real use.

Never commit `.env`. Put your live URL and GitHub link in the README after deploying.
