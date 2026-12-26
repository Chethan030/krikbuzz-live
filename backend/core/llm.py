"""Tiny LLM client shared by chat moderation (M5) and commentary / ask (M6).

Provider is Groq (OpenAI-compatible) or Gemini, chosen by env. The key comes from env only.
Uses urllib so there is no extra dependency. Callers must handle LLMError and fall back.
"""
import json
import urllib.error
import urllib.request

from django.conf import settings

DEFAULT_MODELS = {"groq": "llama-3.1-8b-instant", "gemini": "gemini-2.0-flash"}
USER_AGENT = "krikbuzz-live/1.0"  # some providers sit behind Cloudflare, which blocks urllib's default agent


class LLMError(Exception):
    pass


def enabled():
    return bool(settings.LLM_API_KEY)


def _model():
    return settings.LLM_MODEL or DEFAULT_MODELS.get(settings.LLM_PROVIDER, DEFAULT_MODELS["groq"])


def _post(url, headers, payload, timeout):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT, **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as e:
        raise LLMError(f"LLM request failed: {e.__class__.__name__}") from e


def complete(system, user, max_tokens=50, timeout=3.0):
    """Send one system + user message, return the reply text. Raises LLMError on any failure."""
    if not enabled():
        raise LLMError("LLM_API_KEY is not set")
    key = settings.LLM_API_KEY
    try:
        if settings.LLM_PROVIDER == "gemini":
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{_model()}:generateContent"
            data = _post(
                url,
                {"x-goog-api-key": key},
                {
                    "systemInstruction": {"parts": [{"text": system}]},
                    "contents": [{"role": "user", "parts": [{"text": user}]}],
                    "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0},
                },
                timeout,
            )
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        data = _post(
            "https://api.groq.com/openai/v1/chat/completions",
            {"Authorization": f"Bearer {key}"},
            {
                "model": _model(),
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "max_tokens": max_tokens,
                "temperature": 0,
            },
            timeout,
        )
        return data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError) as e:
        raise LLMError("Unexpected LLM response shape") from e
