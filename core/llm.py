"""Provider-agnostic LLM client. Supports Google Gemini (free-tier API key) and local Ollama.

Only plain HTTP (requests) is used, so no extra SDKs are needed. Set LLM_PROVIDER in .env to
'gemini', 'ollama' or 'none'. With 'none' the app still works and uses offline templates.
"""
from __future__ import annotations

import requests

from . import config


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


def _gemini(system: str, messages: list[dict], max_tokens: int) -> str:
    key = config.gemini_api_key()
    if not key:
        raise LLMError("GEMINI_API_KEY is not set. Add it to your .env file.")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{config.gemini_model()}:generateContent"
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [
            {"role": "model" if m["role"] == "assistant" else "user",
             "parts": [{"text": m["content"]}]}
            for m in messages
        ],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": max_tokens},
    }
    try:
        resp = requests.post(url, json=body, headers={"x-goog-api-key": key},
                             timeout=config.llm_timeout())
    except requests.RequestException as exc:
        raise LLMError(f"Could not reach the Gemini API: {exc.__class__.__name__}.") from exc
    if resp.status_code == 429:
        raise LLMError("Gemini rate/quota limit reached. Wait a minute and try again.")
    if resp.status_code != 200:
        raise LLMError(f"Gemini API error {resp.status_code}: {_error_text(resp)}")
    data = resp.json()
    try:
        parts = data["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts).strip()
    except (KeyError, IndexError, TypeError):
        text = ""
    if not text:
        raise LLMError("The model returned no text (the response may have been blocked).")
    return text


def _ollama(system: str, messages: list[dict], max_tokens: int) -> str:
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
    return text


def complete(system: str, messages: list[dict], max_tokens: int = 2048) -> str:
    """messages: [{'role': 'user'|'assistant', 'content': str}, ...] starting with a user turn."""
    provider = config.llm_provider()
    if provider == "gemini":
        return _gemini(system, messages, max_tokens)
    if provider == "ollama":
        return _ollama(system, messages, max_tokens)
    raise LLMError("No AI model is configured. Set LLM_PROVIDER in your .env file.")


def test_connection() -> tuple[bool, str]:
    try:
        reply = complete("Reply with the single word OK.",
                         [{"role": "user", "content": "Say OK."}], max_tokens=64)
        return True, f"Connected. Model replied: {reply[:60]}"
    except LLMError as exc:
        return False, str(exc)
