"""Central configuration. Everything comes from environment variables (a .env file is supported)."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

MAX_PDF_PAGES = 30


def _get_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def db_path() -> Path:
    return Path(os.getenv("DB_PATH") or BASE_DIR / "data" / "app.db")


def max_upload_mb() -> int:
    return _get_int("MAX_UPLOAD_MB", 10)


def llm_provider() -> str:
    """'gemini', 'ollama' or 'none'."""
    return os.getenv("LLM_PROVIDER", "none").strip().lower()


def gemini_api_key() -> str:
    return os.getenv("GEMINI_API_KEY", "").strip()


def gemini_model() -> str:
    # "gemini-flash-latest" is an alias that Google points at the current Flash model.
    return os.getenv("GEMINI_MODEL", "gemini-flash-latest").strip()


def gemini_fallback_models() -> list[str]:
    """Models tried (in order) when the main model is busy (503) or not found (404)."""
    raw = os.getenv("GEMINI_FALLBACK_MODELS", "gemini-flash-lite-latest")
    return [m.strip() for m in raw.split(",") if m.strip()]


def ollama_host() -> str:
    return os.getenv("OLLAMA_HOST", "http://localhost:11434").strip().rstrip("/")


def ollama_model() -> str:
    return os.getenv("OLLAMA_MODEL", "llama3.2").strip()


def llm_timeout() -> int:
    return _get_int("LLM_TIMEOUT_SECONDS", 120)


def tesseract_cmd() -> str:
    return os.getenv("TESSERACT_CMD", "").strip()
