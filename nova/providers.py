"""Online provider presets for the one-key online fallback.

OpenCode Zen exposes an OpenAI-compatible endpoint. FreeLLMAPI is normally a
local router, so its default URL points at localhost; the desktop app may use
31415 instead of 3001 and the UI's Test button tries both.
"""
from __future__ import annotations

from typing import Any

ONLINE_PRESETS: dict[str, dict[str, Any]] = {
    "opencode": {
        "id": "opencode",
        "label": "OpenCode Zen",
        "base_url": "https://opencode.ai/inference/openai/v1",
        "model": "deepseek-v4.1-flash-free",
        "models": [
            "deepseek-v4.1-flash-free",
            "big-pickle",
            "tidepool-alpha-free",
            "seaglass-alpha-free",
            "gpt-5-nano",
        ],
        "key_label": "OpenCode app key",
        "key_prefix": "sk-",
        "help": "Paste the API key from your OpenCode Console. Free models are available on a limited basis.",
        "url": "https://opencode.ai/console",
    },
    "freellmapi": {
        "id": "freellmapi",
        "label": "FreeLLMAPI (local router)",
        "base_url": "http://127.0.0.1:3001/v1",
        "model": "auto",
        "models": ["auto", "auto:fast", "auto:smart", "fusion"],
        "key_label": "FreeLLMAPI universal key",
        "key_prefix": "freellmapi-",
        "help": "Start the FreeLLMAPI desktop app/router, then paste its unified key. If the app uses port 31415, Test will find it automatically.",
        "url": "https://freellmapi.co/",
    },
    "groq": {
        "id": "groq",
        "label": "Groq",
        "base_url": "https://api.groq.com/openai/v1",
        "model": "llama-3.1-8b-instant",
        "models": ["llama-3.1-8b-instant", "llama-3.3-70b-versatile"],
        "key_label": "Groq API key",
        "key_prefix": "gsk_",
        "help": "Fast hosted inference. Create a key in the Groq console.",
        "url": "https://console.groq.com/keys",
    },
    "openrouter": {
        "id": "openrouter",
        "label": "OpenRouter",
        "base_url": "https://openrouter.ai/api/v1",
        "model": "meta-llama/llama-3.1-8b-instruct:free",
        "models": [
            "meta-llama/llama-3.1-8b-instruct:free",
            "openai/gpt-4o-mini",
        ],
        "key_label": "OpenRouter API key",
        "key_prefix": "sk-or-",
        "help": "One key for many models. Free models are marked with :free.",
        "url": "https://openrouter.ai/keys",
    },
    "openai": {
        "id": "openai",
        "label": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "models": ["gpt-4o-mini", "gpt-4.1-mini"],
        "key_label": "OpenAI API key",
        "key_prefix": "sk-",
        "help": "Use a normal OpenAI API key. This is separate from a ChatGPT subscription.",
        "url": "https://platform.openai.com/api-keys",
    },
    "custom": {
        "id": "custom",
        "label": "Custom OpenAI-compatible",
        "base_url": "",
        "model": "",
        "models": [],
        "key_label": "API key",
        "key_prefix": "",
        "help": "Any endpoint that supports POST /chat/completions. Include /v1 if your provider expects it.",
        "url": "",
    },
}


def public_presets() -> list[dict[str, Any]]:
    return [
        {
            "id": preset["id"],
            "label": preset["label"],
            "base_url": preset["base_url"],
            "model": preset["model"],
            "models": preset["models"],
            "key_label": preset["key_label"],
            "key_prefix": preset["key_prefix"],
            "help": preset["help"],
            "url": preset["url"],
        }
        for preset in ONLINE_PRESETS.values()
    ]


def preset_for(base_url: str, model: str = "", current: str = "") -> str:
    base = (base_url or "").rstrip("/").lower()
    if current in ONLINE_PRESETS:
        return current
    for preset in ONLINE_PRESETS.values():
        candidate = str(preset["base_url"]).rstrip("/").lower()
        if candidate and base == candidate:
            return str(preset["id"])
    if "opencode.ai" in base:
        return "opencode"
    if "freellmapi" in base or "127.0.0.1:3001" in base or "localhost:3001" in base:
        return "freellmapi"
    if "groq.com" in base:
        return "groq"
    if "openrouter.ai" in base:
        return "openrouter"
    if "api.openai.com" in base:
        return "openai"
    return "custom" if current not in ONLINE_PRESETS else current
