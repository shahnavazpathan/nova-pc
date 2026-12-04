"""Tiny LLM client: Ollama (local) or any OpenAI-compatible endpoint.

No third-party dependencies - only urllib - so the base install stays light.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from .config import Config


class LLMError(RuntimeError):
    pass


def _post_json(url: str, payload: dict, headers: dict | None = None, timeout: int = 180) -> dict:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        raise LLMError(f"HTTP {exc.code}: {detail}") from exc
    except Exception as exc:  # noqa: BLE001 - surface a readable message
        raise LLMError(str(exc)) from exc


def _get_json(url: str, timeout: int = 4) -> Any:
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


class Ollama:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def list_models(self) -> list[str]:
        try:
            data = _get_json(f"{self.base_url}/api/tags")
            return sorted(m.get("name", "") for m in data.get("models", []) if m.get("name"))
        except Exception:
            return []

    def chat(self, messages: list[dict], model: str, temperature: float, num_ctx: int) -> str:
        payload = {
            "model": model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": temperature, "num_ctx": num_ctx},
        }
        data = _post_json(f"{self.base_url}/api/chat", payload)
        return str((data.get("message") or {}).get("content") or "").strip()


class OpenAICompat:
    def __init__(self, base_url: str, api_key: str, model: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model

    def chat(self, messages: list[dict], temperature: float, max_tokens: int) -> str:
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        data = _post_json(
            f"{self.base_url}/chat/completions",
            payload,
            headers={"Authorization": f"Bearer {self.api_key}"},
        )
        choices = data.get("choices") or []
        if not choices:
            return ""
        return str((choices[0].get("message") or {}).get("content") or "").strip()


class LLM:
    """Routes between local Ollama and an optional online fallback."""

    def __init__(self, config: Config) -> None:
        self.config = config

    # ---- local ------------------------------------------------------------
    @property
    def ollama(self) -> Ollama:
        return Ollama(str(self.config.get("ollama_url", "http://127.0.0.1:11434")))

    def local_models(self) -> list[str]:
        return self.ollama.list_models()

    def local_ready(self) -> bool:
        return bool(self.local_models())

    def local_chat(self, messages: list[dict]) -> str:
        return self.ollama.chat(
            messages,
            model=str(self.config.get("model", "phi3:mini")),
            temperature=float(self.config.get("temperature", 0.4)),
            num_ctx=int(self.config.get("num_ctx", 2048)),
        )

    # ---- online -----------------------------------------------------------
    def online_ready(self) -> bool:
        return bool(
            self.config.get("online.enabled")
            and self.config.get("online.api_key")
            and self.config.get("online.base_url")
            and self.config.get("online.model")
        )

    def online_chat(self, messages: list[dict]) -> str:
        client = OpenAICompat(
            str(self.config.get("online.base_url")),
            str(self.config.get("online.api_key")),
            str(self.config.get("online.model")),
        )
        return client.chat(
            messages,
            temperature=float(self.config.get("temperature", 0.4)),
            max_tokens=int(self.config.get("max_tokens", 512)),
        )

    # ---- public -----------------------------------------------------------
    def chat(self, messages: list[dict]) -> tuple[str, str]:
        """Return (text, provider_used). Raises LLMError if nothing works."""
        provider = str(self.config.get("provider", "auto")).lower()
        errors: list[str] = []

        if provider in ("auto", "ollama"):
            try:
                text = self.local_chat(messages)
                if text:
                    return text, "ollama"
                errors.append("local model returned an empty reply")
            except LLMError as exc:
                errors.append(f"ollama: {exc}")

        if provider == "openai" or (provider == "auto" and self.online_ready()):
            if self.online_ready():
                try:
                    text = self.online_chat(messages)
                    if text:
                        return text, "online"
                    errors.append("online model returned an empty reply")
                except LLMError as exc:
                    errors.append(f"online: {exc}")
            else:
                errors.append("online fallback is not configured")

        raise LLMError("; ".join(errors) or "no model available")

    def status(self) -> dict[str, Any]:
        models = self.local_models()
        return {
            "ollama": bool(models),
            "models": models,
            "model": self.config.get("model"),
            "online": self.online_ready(),
            "online_model": self.config.get("online.model"),
        }
