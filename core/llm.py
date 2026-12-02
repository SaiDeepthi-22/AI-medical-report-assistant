"""Provider-agnostic LLM client. Supports Google Gemini (free-tier API key) and local Ollama.

Only plain HTTP (requests) is used, so no extra SDKs are needed. Set LLM_PROVIDER in .env to
'gemini', 'ollama' or 'none'. With 'none' the app still works and uses offline templates.
"""
from __future__ import annotations

import time

import requests

from . import config

RETRY_DELAY = 2.0  # seconds to wait before the one retry per model
_RETRYABLE = {429, 500, 503, 504}


class LLMError(Exception):
    """User-friendly error from the AI provider."""


def provider_status() -> dict:
    provider = config.llm_provider()
    if provider == "gemini":
        ok = bool(config.gemini_api_key())
        return {"provider": "gemini", "model": config.gemini_model(), "configured": ok,
                "detail": "Gemini API key found." if ok else "GEMINI_API_KEY is missing in .env."}
    if provider == "ollama":
        return {"provider": "ollama", "model": config.ollama_model(), "configured": True,
                "detail": f"Using Ollama at {config.ollama_host()}."}
    return {"provider": "none", "model": "", "configured": False,
            "detail": "No AI model configured (LLM_PROVIDER=none). Offline mode is active."}


def is_available() -> bool:
    return provider_status()["configured"]


def source_label() -> str:
    s = provider_status()
    return f"{s['provider']}:{s['model']}" if s["configured"] else "offline-template"


def _error_text(resp: requests.Response) -> str:
    try:
        data = resp.json()
        err = data.get("error")
        if isinstance(err, dict):
            return err.get("message", str(err))
        return str(err or data)
    except ValueError:
        return resp.text[:200]


def _gemini_failure(status: int, message: str) -> LLMError:
    if status == 429:
        return LLMError("Gemini rate/quota limit reached. Wait a minute and try again.")
    if status in (500, 503, 504):
        return LLMError("Google's Gemini servers are busy right now (high demand). Please try "
                        "again in a minute. Tip: set GEMINI_MODEL / GEMINI_FALLBACK_MODELS to "
                        "other models (Profile page lists the models your key can use).")
    if status == 404:
        return LLMError("Gemini model not found for your key. Open Profile & Settings -> "
                        "'Show Gemini models' and put a listed model name in GEMINI_MODEL. "
                        f"Details: {message}")
    return LLMError(f"Could not reach the Gemini API: {message}.")


def _gemini(system: str, messages: list[dict], max_tokens: int) -> tuple[str, str]:
    """Return (text, label). Retries once per model, then falls back to the next model."""
    key = config.gemini_api_key()
    if not key:
        raise LLMError("GEMINI_API_KEY is not set. Add it to your .env file or environment.")
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [
            {"role": "model" if m["role"] == "assistant" else "user",
             "parts": [{"text": m["content"]}]}
            for m in messages
        ],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": max_tokens},
    }
    primary = config.gemini_model()
    models = [primary] + [m for m in config.gemini_fallback_models() if m != primary]
    last_status, last_msg = 0, "unknown error"
    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        for attempt in range(2):
            try:
                resp = requests.post(url, json=body, headers={"x-goog-api-key": key},
                                     timeout=config.llm_timeout())
            except requests.RequestException as exc:
                last_status, last_msg = 0, exc.__class__.__name__
                if attempt == 0:
                    time.sleep(RETRY_DELAY)
                continue
            if resp.status_code == 200:
                data = resp.json()
                try:
                    parts = data["candidates"][0]["content"]["parts"]
                    text = "".join(p.get("text", "") for p in parts).strip()
                except (KeyError, IndexError, TypeError):
                    text = ""
                if not text:
                    raise LLMError("The model returned no text (the response may have been blocked).")
                return text, f"gemini:{model}"
            last_status, last_msg = resp.status_code, _error_text(resp)
            if resp.status_code == 404:
                break  # this model name is not available: try the next one
            if resp.status_code in _RETRYABLE:
                if attempt == 0:
                    time.sleep(RETRY_DELAY)
                continue
            raise LLMError(f"Gemini API error {resp.status_code}: {last_msg}")  # bad key etc.
    raise _gemini_failure(last_status, last_msg)


def list_gemini_models() -> list[str]:
    """Models that your API key can use for text generation (for troubleshooting)."""
    key = config.gemini_api_key()
    if not key:
        raise LLMError("GEMINI_API_KEY is not set.")
    try:
        resp = requests.get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
                            headers={"x-goog-api-key": key}, timeout=config.llm_timeout())
    except requests.RequestException as exc:
        raise LLMError(f"Could not reach the Gemini API: {exc.__class__.__name__}.") from exc
    if resp.status_code != 200:
        raise LLMError(f"Gemini API error {resp.status_code}: {_error_text(resp)}")
    names = [m["name"].removeprefix("models/") for m in resp.json().get("models", [])
             if "generateContent" in m.get("supportedGenerationMethods", [])]
    return sorted(names)


def _ollama(system: str, messages: list[dict], max_tokens: int) -> tuple[str, str]:
    body = {
        "model": config.ollama_model(),
        "stream": False,
        "messages": [{"role": "system", "content": system}] + messages,
        "options": {"temperature": 0.2, "num_predict": max_tokens},
    }
    try:
        resp = requests.post(f"{config.ollama_host()}/api/chat", json=body,
                             timeout=config.llm_timeout())
    except requests.ConnectionError as exc:
        raise LLMError(
            f"Could not connect to Ollama at {config.ollama_host()}. Start it with "
            f"`ollama serve` and make sure the model is pulled: `ollama pull {config.ollama_model()}`."
        ) from exc
    except requests.RequestException as exc:
        raise LLMError(f"Ollama request failed: {exc.__class__.__name__}.") from exc
    if resp.status_code != 200:
        raise LLMError(f"Ollama error {resp.status_code}: {_error_text(resp)}")
    try:
        text = resp.json()["message"]["content"].strip()
    except (KeyError, TypeError, ValueError):
        text = ""
    if not text:
        raise LLMError("Ollama returned an empty answer.")
    return text, f"ollama:{config.ollama_model()}"


def complete_with_model(system: str, messages: list[dict],
                        max_tokens: int = 2048) -> tuple[str, str]:
    """Like complete() but also returns which model actually answered (e.g. 'gemini:...')."""
    provider = config.llm_provider()
    if provider == "gemini":
        return _gemini(system, messages, max_tokens)
    if provider == "ollama":
        return _ollama(system, messages, max_tokens)
    raise LLMError("No AI model is configured. Set LLM_PROVIDER in your .env file.")


def complete(system: str, messages: list[dict], max_tokens: int = 2048) -> str:
    """messages: [{'role': 'user'|'assistant', 'content': str}, ...] starting with a user turn."""
    return complete_with_model(system, messages, max_tokens)[0]


def test_connection() -> tuple[bool, str]:
    try:
        reply, label = complete_with_model("Reply with the single word OK.",
                                           [{"role": "user", "content": "Say OK."}], max_tokens=64)
        return True, f"Connected using {label}. Model replied: {reply[:60]}"
    except LLMError as exc:
        return False, str(exc)
