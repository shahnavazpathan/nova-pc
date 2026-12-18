"""Tiny LLM client: Ollama (local) or any OpenAI-compatible endpoint.

No third-party dependencies - only urllib - so the base install stays light.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any, Callable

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

    def ready(self) -> bool:
        try:
            _get_json(f"{self.base_url}/api/tags")
            return True
        except Exception:
            return False

    def list_models(self) -> list[str]:
        try:
            data = _get_json(f"{self.base_url}/api/tags")
            return sorted(m.get("name", "") for m in data.get("models", []) if m.get("name"))
        except Exception:
            return []

    def pull(self, model: str, on_progress: Callable[[dict], None] | None = None) -> None:
        """Download a model, reporting Ollama's progress lines."""
        payload = json.dumps({"model": model, "stream": True}).encode("utf-8")
        req = urllib.request.Request(f"{self.base_url}/api/pull", data=payload, method="POST")
        req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                for raw in resp:
                    line = raw.decode("utf-8", "replace").strip()
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                    except Exception:
                        continue
                    if data.get("error"):
                        raise LLMError(str(data["error"]))
                    if on_progress:
                        total = int(data.get("total") or 0)
                        completed = int(data.get("completed") or 0)
                        percent = round(completed * 100 / total) if total else 0
                        on_progress(
                            {
                                "status": str(data.get("status") or "downloading"),
                                "percent": max(0, min(100, percent)),
                                "completed": completed,
                                "total": total,
                            }
                        )
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:300]
            raise LLMError(f"HTTP {exc.code}: {detail}") from exc
        except LLMError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise LLMError(str(exc)) from exc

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
        return self.ollama.ready()

    def pull_model(self, name: str, on_progress: Callable[[dict], None] | None = None) -> None:
        name = (name or "").strip()
        if not name:
            raise LLMError("Choose a model to install.")
        self.ollama.pull(name, on_progress)

    def local_chat(self, messages: list[dict]) -> str:
        return self.ollama.chat(
            messages,
            model=str(self.config.get("model", "qwen2.5:1.5b")),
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

    def test_online(
        self,
        base_url: str,
        api_key: str,
        model: str,
        preset: str = "",
    ) -> dict[str, Any]:
        """Send one tiny request and report what happened.

        FreeLLMAPI's desktop app sometimes listens on 31415 instead of 3001,
        so those two local URLs are tried automatically.
        """
        base = (base_url or "").strip().rstrip("/")
        key = (api_key or "").strip()
        model = (model or "").strip() or "auto"
        if not base:
            return {"ok": False, "message": "Enter a base URL first."}
        if not key:
            return {"ok": False, "message": "Paste the API key first."}

        candidates = [base]
        low = base.lower()
        if preset == "freellmapi" or "127.0.0.1:3001" in low or "localhost:3001" in low:
            for alt in ("http://127.0.0.1:31415/v1", "http://localhost:3001/v1"):
                if alt.rstrip("/").lower() != low:
                    candidates.append(alt)

        errors: list[str] = []
        for candidate in candidates:
            started = time.time()
            try:
                _post_json(
                    f"{candidate}/chat/completions",
                    {
                        "model": model,
                        "messages": [{"role": "user", "content": "Reply with the word OK."}],
                        "temperature": 0,
                        "max_tokens": 8,
                    },
                    headers={"Authorization": f"Bearer {key}"},
                    timeout=30,
                )
                latency = int((time.time() - started) * 1000)
                return {
                    "ok": True,
                    "message": f"Connected to {candidate} in {latency} ms.",
                    "base_url": candidate,
                    "model": model,
                    "latency_ms": latency,
                }
            except LLMError as exc:
                text = str(exc)
                errors.append(f"{candidate}: {text}")
                if "HTTP 401" in text or "HTTP 403" in text:
                    break
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{candidate}: {exc}")
        return {
            "ok": False,
            "message": errors[-1] if errors else "Could not connect.",
            "errors": errors,
        }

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
            "ollama": self.ollama.ready(),
            "models": models,
            "model": self.config.get("model"),
            "ollama_url": self.config.get("ollama_url"),
            "online": self.online_ready(),
            "online_preset": self.config.get("online.preset"),
            "online_model": self.config.get("online.model"),
        }
