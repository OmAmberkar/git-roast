"""Bring-your-own-key AI verdicts.

Works with keys from several AI providers. A key is sent only to the provider it
belongs to, and every endpoint below is a fixed, hard-coded URL, so a user can
never point the server at an address of their choosing.
"""

import json
import logging
import os
import re
from dataclasses import dataclass

import requests

log = logging.getLogger("git-roast")

REQUEST_TIMEOUT = 60
ANTHROPIC_VERSION = "2023-06-01"


class AIError(Exception):
    """Raised when the AI verdict cannot be produced. `code` is the ai_error value sent to the UI."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Provider:
    id: str
    label: str
    # "gemini" and "anthropic" have their own request format. "openai" covers every
    # provider that speaks the OpenAI chat-completions format (OpenAI, OpenRouter, Groq, ...).
    protocol: str
    url: str
    default_models: str
    # Key prefixes used to recognise a key. The longest matching prefix wins.
    key_prefixes: tuple[str, ...]
    # HTTP statuses that mean the key itself is bad. Gemini answers 400 for a bad key.
    reject_statuses: tuple[int, ...] = (401, 403)


PROVIDERS: dict[str, Provider] = {
    p.id: p
    for p in [
        Provider(
            id="gemini",
            label="Google Gemini",
            protocol="gemini",
            url="https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            default_models="gemini-2.5-flash,gemini-flash-latest",
            key_prefixes=("AIza",),
            reject_statuses=(400, 401, 403),
        ),
        Provider(
            id="openai",
            label="OpenAI (ChatGPT)",
            protocol="openai",
            url="https://api.openai.com/v1/chat/completions",
            default_models="gpt-4o-mini",
            # "sk-" also matches Anthropic, OpenRouter and some DeepSeek keys.
            # Longer prefixes win, so those are recognised first.
            key_prefixes=("sk-proj-", "sk-"),
        ),
        Provider(
            id="anthropic",
            label="Anthropic (Claude)",
            protocol="anthropic",
            url="https://api.anthropic.com/v1/messages",
            default_models="claude-haiku-5-5",
            key_prefixes=("sk-ant-",),
        ),
        Provider(
            id="openrouter",
            label="OpenRouter",
            protocol="openai",
            url="https://openrouter.ai/api/v1/chat/completions",
            default_models="openrouter/auto",
            key_prefixes=("sk-or-",),
        ),
        Provider(
            id="groq",
            label="Groq",
            protocol="openai",
            url="https://api.groq.com/openai/v1/chat/completions",
            default_models="llama-3.3-70b-versatile",
            key_prefixes=("gsk_",),
        ),
        Provider(
            id="deepseek",
            label="DeepSeek",
            protocol="openai",
            url="https://api.deepseek.com/v1/chat/completions",
            default_models="deepseek-chat",
            key_prefixes=(),  # Same shape as OpenAI keys, so the user picks it.
        ),
        Provider(
            id="mistral",
            label="Mistral",
            protocol="openai",
            url="https://api.mistral.ai/v1/chat/completions",
            default_models="mistral-small-latest",
            key_prefixes=(),  # No fixed prefix, so the user picks it.
        ),
        Provider(
            id="xai",
            label="xAI (Grok)",
            protocol="openai",
            url="https://api.x.ai/v1/chat/completions",
            default_models="grok-3-mini",
            key_prefixes=("xai-",),
        ),
    ]
}


def detect_provider(key: str) -> str | None:
    """Guess the provider from the key's prefix. Returns None when the prefix is not recognised."""
    best_id, best_len = None, 0
    for provider in PROVIDERS.values():
        for prefix in provider.key_prefixes:
            if key.startswith(prefix) and len(prefix) > best_len:
                best_id, best_len = provider.id, len(prefix)
    return best_id


def models_for(provider: Provider) -> list[str]:
    # Overridable per provider, e.g. OPENAI_MODELS="gpt-4o,gpt-4o-mini". GEMINI_MODELS keeps working.
    raw = os.getenv(f"{provider.id.upper()}_MODELS", provider.default_models)
    return [m.strip() for m in raw.split(",") if m.strip()]


def _build_request(provider: Provider, api_key: str, model: str, prompt: str):
    user_message = [{"role": "user", "content": prompt}]
    if provider.protocol == "gemini":
        return (
            provider.url.format(model=model),
            {"x-goog-api-key": api_key, "Content-Type": "application/json"},
            {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.9},
            },
        )
    if provider.protocol == "anthropic":
        return (
            provider.url,
            {
                "x-api-key": api_key,
                "anthropic-version": ANTHROPIC_VERSION,
                "Content-Type": "application/json",
            },
            {"model": model, "max_tokens": 1024, "temperature": 0.9, "messages": user_message},
        )
    return (
        provider.url,
        {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        {"model": model, "temperature": 0.9, "messages": user_message},
    )


def _read_text(provider: Provider, data: dict) -> str:
    if provider.protocol == "gemini":
        return data["candidates"][0]["content"]["parts"][0]["text"]
    if provider.protocol == "anthropic":
        return "".join(block.get("text", "") for block in data["content"] if block.get("type") == "text")
    return data["choices"][0]["message"]["content"]


def call_ai(provider_id: str, api_key: str, prompt: str) -> dict:
    """Ask the provider for the verdict JSON. Tries each configured model in turn.

    Raises AIError("AI_KEY_REJECTED") when the key is bad, and AIError("AI_UNAVAILABLE")
    when every model fails. Never logs the key.
    """
    provider = PROVIDERS[provider_id]
    last_err = None
    for model in models_for(provider):
        url, headers, body = _build_request(provider, api_key, model, prompt)
        log.info("Attempting AI roast with %s model: %s", provider.label, model)
        try:
            res = requests.post(url, headers=headers, json=body, timeout=REQUEST_TIMEOUT)
        except requests.RequestException as e:
            last_err = f"network error on {model}"
            log.warning("AI request failed on %s: %s", model, e)
            continue

        if res.status_code in provider.reject_statuses:
            # The key itself is bad. Trying other models will not help.
            log.warning("%s rejected the key (HTTP %s)", provider.label, res.status_code)
            raise AIError("AI_KEY_REJECTED")
        if res.status_code != 200:
            last_err = f"HTTP {res.status_code} on {model}"
            log.warning("Model %s failed: HTTP %s", model, res.status_code)
            continue

        try:
            text = _read_text(provider, res.json())
            json_match = re.search(r"\{.*\}", text, re.DOTALL)
            return json.loads(json_match.group() if json_match else text)
        except (KeyError, IndexError, TypeError, ValueError):
            last_err = f"unreadable response from {model}"
            log.warning("Could not parse response from %s", model)

    log.error("All %s models failed: %s", provider.label, last_err)
    raise AIError("AI_UNAVAILABLE")
