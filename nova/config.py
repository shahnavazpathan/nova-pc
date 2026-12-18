"""Configuration for Nova PC.

Everything lives in %APPDATA%/NovaPC/config.json so the app folder can stay
read-only (and so settings survive updates).
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Any

APP_NAME = "NovaPC"
APP_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / APP_NAME
CONFIG_PATH = APP_DIR / "config.json"

DEFAULTS: dict[str, Any] = {
    "name": "Nova",
    "theme": "dark",
    "provider": "auto",  # auto | ollama | openai
    "ollama_url": "http://127.0.0.1:11434",
    "model": "qwen2.5:1.5b",
    "temperature": 0.4,
    "num_ctx": 2048,
    "max_tokens": 512,
    "online": {
        "enabled": False,
        "preset": "opencode",
        "base_url": "https://opencode.ai/inference/openai/v1",
        "api_key": "",
        "model": "deepseek-v4.1-flash-free",
    },
    "voice": {
        "enabled": True,
        "tts": True,
        "rate": 0,
        "stt_model": "base.en",
        "wake_word": False,
        "wake_model": "hey_jarvis",
        "hotkey": "ctrl+alt+space",
    },
    "ui": {
        "port": 8765,
        "open_window": True,
    },
    "safe_mode": True,
    "search_engine": "https://www.google.com/search?q=",
    "music_service": "youtube",
    "personality": (
        "You are {name}, a concise, friendly desktop assistant. "
        "Answer in 1-2 short sentences unless the user asks for detail. "
        "Never invent actions you did not take."
    ),
    "history_limit": 40,
}


def _deep_merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


class Config:
    def __init__(self, path: Path = CONFIG_PATH) -> None:
        self.path = path
        self.data: dict[str, Any] = copy.deepcopy(DEFAULTS)
        self.load()

    def load(self) -> None:
        try:
            if self.path.exists():
                raw = json.loads(self.path.read_text(encoding="utf-8-sig"))
                if isinstance(raw, dict):
                    self.data = _deep_merge(DEFAULTS, raw)
                    # Older configs predate provider presets. Keep their custom
                    # endpoint instead of pretending it is the OpenCode preset.
                    if isinstance(raw.get("online"), dict) and "preset" not in raw["online"]:
                        self.data["online"]["preset"] = "custom"
        except Exception:
            # A broken config should never stop Nova from starting.
            self.data = copy.deepcopy(DEFAULTS)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.path)

    # ---- convenience accessors -------------------------------------------
    def get(self, dotted: str, default: Any = None) -> Any:
        node: Any = self.data
        for part in dotted.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def set(self, dotted: str, value: Any) -> None:
        parts = dotted.split(".")
        node = self.data
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = value

    def update(self, patch: dict[str, Any]) -> None:
        self.data = _deep_merge(self.data, patch)

    @property
    def name(self) -> str:
        return str(self.data.get("name") or "Nova").strip() or "Nova"

    def system_prompt(self) -> str:
        template = str(self.data.get("personality") or DEFAULTS["personality"])
        # replace instead of format(): users may type braces in their personality
        return template.replace("{name}", self.name)
