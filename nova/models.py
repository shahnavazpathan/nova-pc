"""Ollama model catalog and pocket-ai-style fit recommendations.

The rules mirror pocket-ai:
* a model should use at most ~80% of total RAM;
* it should fit in the RAM that is free right now, with some headroom;
* the download needs roughly 0.3 GB of free disk space.

The catalog contains small models that make sense on a 4-core CPU / 8 GB RAM
machine. Nova uses Ollama, so the install names are Ollama tags.
"""
from __future__ import annotations

from typing import Any

OLLAMA_DOWNLOAD = "https://ollama.com/download"

CATALOG: list[dict[str, Any]] = [
    {
        "id": "qwen25-05b",
        "ollama": "qwen2.5:0.5b",
        "name": "Qwen2.5 0.5B",
        "size_gb": 0.40,
        "ram_gb": 1.0,
        "speed": "fast",
        "tps": "~40",
        "tag": "tiny",
        "note": "Tiny, very fast, simple answers.",
    },
    {
        "id": "llama32-1b",
        "ollama": "llama3.2:1b",
        "name": "Llama 3.2 1B",
        "size_gb": 0.81,
        "ram_gb": 1.4,
        "speed": "fast",
        "tps": "~25",
        "tag": "voice",
        "note": "Quick helper and a good voice assistant.",
    },
    {
        "id": "gemma3-1b",
        "ollama": "gemma3:1b",
        "name": "Gemma 3 1B",
        "size_gb": 0.81,
        "ram_gb": 1.4,
        "speed": "fast",
        "tps": "~25",
        "tag": "",
        "note": "Quick and comfortable with many languages.",
    },
    {
        "id": "qwen25-15b",
        "ollama": "qwen2.5:1.5b",
        "name": "Qwen2.5 1.5B",
        "size_gb": 0.99,
        "ram_gb": 1.6,
        "speed": "fast",
        "tps": "~18",
        "tag": "best",
        "best": True,
        "note": "Best start: fast, small and smart enough for daily use.",
    },
    {
        "id": "qwen3-17b",
        "ollama": "qwen3:1.7b",
        "name": "Qwen3 1.7B",
        "size_gb": 1.28,
        "ram_gb": 1.9,
        "speed": "fast",
        "tps": "~16",
        "tag": "",
        "note": "Newer model that thinks before answering.",
    },
    {
        "id": "gemma2-2b",
        "ollama": "gemma2:2b",
        "name": "Gemma 2 2B",
        "size_gb": 1.71,
        "ram_gb": 2.3,
        "speed": "ok",
        "tps": "~12",
        "tag": "",
        "note": "Friendly writer with a slightly slower pace.",
    },
    {
        "id": "qwen25-3b",
        "ollama": "qwen2.5:3b",
        "name": "Qwen2.5 3B",
        "size_gb": 1.93,
        "ram_gb": 2.5,
        "speed": "ok",
        "tps": "~10",
        "tag": "",
        "note": "Smarter, but noticeably slower on a 4-core CPU.",
    },
    {
        "id": "llama32-3b",
        "ollama": "llama3.2:3b",
        "name": "Llama 3.2 3B",
        "size_gb": 2.02,
        "ram_gb": 2.6,
        "speed": "ok",
        "tps": "~10",
        "tag": "",
        "note": "Smarter general assistant; still usable on 8 GB.",
    },
    {
        "id": "phi35-mini",
        "ollama": "phi3.5:mini",
        "name": "Phi-3.5 mini 3.8B",
        "size_gb": 2.39,
        "ram_gb": 3.0,
        "speed": "ok",
        "tps": "~8",
        "tag": "",
        "note": "Good at maths and logic.",
    },
    {
        "id": "gemma3-4b",
        "ollama": "gemma3:4b",
        "name": "Gemma 3 4B",
        "size_gb": 2.49,
        "ram_gb": 3.1,
        "speed": "ok",
        "tps": "~7",
        "tag": "",
        "note": "Strong for Hindi and other Indian languages.",
    },
    {
        "id": "qwen3-4b",
        "ollama": "qwen3:4b",
        "name": "Qwen3 4B 2507",
        "size_gb": 2.50,
        "ram_gb": 3.1,
        "speed": "ok",
        "tps": "~7",
        "tag": "",
        "note": "One of the smartest small models; slower.",
    },
    {
        "id": "qwen25-7b",
        "ollama": "qwen2.5:7b",
        "name": "Qwen2.5 7B",
        "size_gb": 4.68,
        "ram_gb": 5.3,
        "speed": "slow",
        "tps": "~4",
        "tag": "heavy",
        "note": "Heavy: slow and uses most of the RAM.",
    },
    {
        "id": "llama31-8b",
        "ollama": "llama3.1:8b",
        "name": "Llama 3.1 8B",
        "size_gb": 4.92,
        "ram_gb": 5.5,
        "speed": "slow",
        "tps": "~3",
        "tag": "heavy",
        "note": "Heavy: only try this if the PC is otherwise idle.",
    },
    {
        "id": "qwen3vl-2b",
        "ollama": "qwen2.5vl:3b",
        "name": "Qwen2.5-VL 3B (vision)",
        "size_gb": 2.10,
        "ram_gb": 3.2,
        "speed": "ok",
        "tps": "~8",
        "tag": "vision",
        "vision": True,
        "note": "Can read text and understand images. Needs a vision-capable Ollama.",
    },
]


def _norm_model(name: str) -> str:
    return name.strip().lower().replace(":latest", "")


def _installed_set(installed: list[str] | None) -> set[str]:
    return {_norm_model(str(name)) for name in (installed or []) if str(name).strip()}


def _fits_now(ram_gb: float, free_ram_gb: float) -> bool:
    # Leave a little room for Windows and the app itself.
    return ram_gb <= max(0.6, free_ram_gb - 0.45)


def build_catalog(
    installed: list[str] | None = None,
    system: dict[str, Any] | None = None,
    ollama_ready: bool = False,
) -> dict[str, Any]:
    system = system or {}
    installed_names = [str(name) for name in (installed or []) if str(name).strip()]
    have = _installed_set(installed_names)
    total_ram = float(system.get("ram_total_gb") or 0)
    free_ram = float(system.get("ram_free_gb") or 0)
    free_disk = float(system.get("disk_free_gb") or 0)

    models: list[dict[str, Any]] = []
    for item in CATALOG:
        model = dict(item)
        tag = _norm_model(str(model["ollama"]))
        is_installed = tag in have
        fits_ram = (model["ram_gb"] <= total_ram * 0.8) if total_ram > 0 else True
        fits_now = _fits_now(float(model["ram_gb"]), free_ram) if free_ram > 0 else True
        fits_storage = (model["size_gb"] + 0.3 <= free_disk) if free_disk > 0 else True

        if is_installed:
            status = "installed"
            status_text = "Installed"
        elif not fits_ram:
            status = "too_big"
            status_text = "Too big for total RAM"
        elif not fits_storage:
            status = "no_space"
            status_text = "Not enough free storage"
        elif fits_now:
            status = "ready"
            status_text = "Ready to install"
        else:
            status = "tight"
            status_text = "May use most free RAM"

        model.update(
            {
                "installed": is_installed,
                "fits_ram": fits_ram,
                "fits_now": fits_now,
                "fits_storage": fits_storage,
                "status": status,
                "status_text": status_text,
                "can_install": (not is_installed) and fits_ram and fits_storage,
            }
        )
        models.append(model)

    # Choose the best model that fits total RAM and storage. Prefer the pocket-ai
    # "best" pick, then models that fit in currently free RAM.
    def score(model: dict[str, Any]) -> float:
        if not model["fits_ram"] or not model["fits_storage"]:
            return -999.0
        value = 0.0
        if model.get("best"):
            value += 30
        if model["fits_now"]:
            value += 20
        if model["speed"] == "fast":
            value += 12
        elif model["speed"] == "ok":
            value += 4
        if model.get("vision"):
            value += 2
        value -= float(model["ram_gb"]) * 2.0
        value -= float(model["size_gb"]) * 0.5
        return value

    best = max(models, key=score, default=None)
    if best and score(best) <= -900:
        best = None
    for model in models:
        model["recommended"] = bool(best and model["id"] == best["id"])

    installed_extra = [
        name for name in installed_names if _norm_model(name) not in {_norm_model(m["ollama"]) for m in models}
    ]

    return {
        "models": models,
        "best": best,
        "installed": installed_names,
        "installed_extra": installed_extra,
        "system": system,
        "ollama_ready": bool(ollama_ready),
        "ollama_download": OLLAMA_DOWNLOAD,
    }


def find_model(name: str) -> dict[str, Any] | None:
    key = name.strip().lower()
    for model in CATALOG:
        if key in (str(model["id"]).lower(), str(model["ollama"]).lower()):
            return dict(model)
    return None
