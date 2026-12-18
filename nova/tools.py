"""Windows tools Nova can use.

Every tool returns a short human-readable string (also shown in the UI).
No third-party packages are required for the base set.
"""
from __future__ import annotations

import ctypes
import os
import platform
import shutil
import subprocess
import threading
import time
import urllib.parse
import webbrowser
from pathlib import Path
from typing import Any, Callable

from . import system
from .apps import AppIndex
from .config import Config
from .memory import Memory

CREATE_NO_WINDOW = 0x08000000

# Never kill these, even if asked.
PROTECTED = {"explorer.exe", "svchost.exe", "winlogon.exe", "csrss.exe", "lsass.exe"}

VK = {
    "volume_up": 0xAF,
    "volume_down": 0xAE,
    "volume_mute": 0xAD,
    "play_pause": 0xB3,
    "next": 0xB0,
    "prev": 0xB1,
}


def _key(vk: int) -> None:
    user32 = ctypes.windll.user32
    user32.keybd_event(vk, 0, 0, 0)
    user32.keybd_event(vk, 0, 2, 0)


def _run_hidden(args: list[str], timeout: int = 15) -> subprocess.CompletedProcess:
    return subprocess.run(
        args,
        capture_output=True,
        text=True,
        timeout=timeout,
        creationflags=CREATE_NO_WINDOW,
    )


class Tools:
    def __init__(self, config: Config, memory: Memory, on_event: Callable[[dict], None] | None = None) -> None:
        self.config = config
        self.memory = memory
        self.on_event = on_event or (lambda _event: None)
        self._timers: list[threading.Timer] = []
        self.apps = AppIndex()

    # ---- helpers ----------------------------------------------------------
    def _event(self, kind: str, text: str, **extra: Any) -> None:
        try:
            self.on_event({"type": kind, "text": text, **extra})
        except Exception:
            pass

    # ---- tools ------------------------------------------------------------
    def open_app(self, name: str) -> str:
        name = name.strip()
        if not name:
            return "Tell me which app to open."
        ok, message = self.apps.launch(name)
        return message if ok else message

    def close_app(self, name: str) -> str:
        name = name.strip()
        key = name.lower()
        for suffix in (" browser", " app", " application"):
            if key.endswith(suffix):
                key = key[: -len(suffix)]
                break
        image = self.apps.process_for(key)
        if not image and key.endswith(".exe"):
            image = name
        if not image:
            return f"I don't know which process '{name}' is. Try the exact app name."
        if image.lower() in PROTECTED:
            return f"Refusing to close {image} - Windows needs it."
        check = _run_hidden(["tasklist", "/FI", f"IMAGENAME eq {image}", "/NH"])
        if image.lower() not in (check.stdout or "").lower():
            return f"{name} is not running."
        _run_hidden(["taskkill", "/IM", image, "/F"])
        return f"Closed {name}."

    def web_search(self, query: str) -> str:
        engine = str(self.config.get("search_engine", "https://www.google.com/search?q="))
        webbrowser.open(engine + urllib.parse.quote_plus(query))
        return f"Searching the web for “{query}”."

    def play_media(self, query: str, service: str | None = None) -> str:
        service = (service or str(self.config.get("music_service", "youtube"))).lower()
        q = urllib.parse.quote_plus(query)
        if service == "spotify":
            os.startfile(f"spotify:search:{q}")  # type: ignore[attr-defined]
            return f"Searching Spotify for “{query}”."
        if service in ("ytmusic", "youtube music"):
            webbrowser.open(f"https://music.youtube.com/search?q={q}")
            return f"Searching YouTube Music for “{query}”."
        webbrowser.open(f"https://www.youtube.com/results?search_query={q}")
        return f"Playing “{query}” on YouTube."

    def read_clipboard(self) -> str:
        try:
            out = _run_hidden(
                ["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"], timeout=8
            ).stdout.strip()
        except Exception as exc:  # noqa: BLE001
            return f"Could not read the clipboard: {exc}"
        if not out:
            return "Your clipboard is empty."
        if len(out) > 1200:
            out = out[:1200] + "..."
        return f"Clipboard says:\n{out}"

    def screen_text(self) -> str:
        try:
            from PIL import ImageGrab  # type: ignore
            import pytesseract  # type: ignore
        except Exception:
            return (
                "Screen reading needs OCR. Install it with: "
                "pip install pillow pytesseract  (and Tesseract OCR for Windows)."
            )
        try:
            shot = ImageGrab.grab()
            text = pytesseract.image_to_string(shot).strip()
        except Exception as exc:  # noqa: BLE001
            return f"Could not read the screen: {exc}"
        if not text:
            return "I couldn't find readable text on the screen."
        if len(text) > 1200:
            text = text[:1200] + "..."
        return f"On screen:\n{text}"

    def screenshot(self) -> str:
        try:
            from PIL import ImageGrab  # type: ignore
        except Exception:
            return "Screenshots need Pillow: pip install pillow"
        out_dir = Path.home() / "Pictures" / "Nova"
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"screenshot-{time.strftime('%Y%m%d-%H%M%S')}.png"
        ImageGrab.grab().save(path)
        return f"Screenshot saved to {path}"

    def volume(self, action: str) -> str:
        action = action.strip().lower()
        if action in ("up", "raise", "increase"):
            _key(VK["volume_up"])
            return "Volume up."
        if action in ("down", "lower", "decrease"):
            _key(VK["volume_down"])
            return "Volume down."
        if action in ("mute", "unmute", "toggle"):
            _key(VK["volume_mute"])
            return "Toggled mute."
        return "Use volume up, volume down or mute."

    def media(self, action: str) -> str:
        action = action.strip().lower()
        mapping = {
            "play": "play_pause",
            "pause": "play_pause",
            "resume": "play_pause",
            "toggle": "play_pause",
            "next": "next",
            "skip": "next",
            "previous": "prev",
            "prev": "prev",
            "back": "prev",
        }
        if action not in mapping:
            return "Use play, pause, next or previous."
        _key(VK[mapping[action]])
        return f"Media: {action}."

    def set_timer(self, minutes: float, label: str = "Timer") -> str:
        seconds = max(1.0, float(minutes) * 60.0)

        def fire() -> None:
            try:
                import winsound

                for _ in range(2):
                    winsound.Beep(880, 350)
                    winsound.Beep(660, 350)
            except Exception:
                pass
            self._event("timer", f"{label} finished.")

        timer = threading.Timer(seconds, fire)
        timer.daemon = True
        timer.start()
        self._timers.append(timer)
        return f"{label} set for {minutes:g} minute(s)."

    def add_note(self, text: str) -> str:
        self.memory.add_note(text)
        return "Noted."

    def list_notes(self) -> str:
        notes = self.memory.notes(10)
        if not notes:
            return "You have no notes yet."
        lines = [f"- {n['text']}" for n in notes]
        return "Your notes:\n" + "\n".join(lines)

    def system_info(self) -> str:
        return system.summary()

    def open_path(self, path: str) -> str:
        target = Path(os.path.expandvars(os.path.expanduser(path.strip().strip('"'))))
        if not target.exists():
            return f"That path does not exist: {target}"
        os.startfile(str(target))  # type: ignore[attr-defined]
        return f"Opened {target}."

    def lock_pc(self) -> str:
        ctypes.windll.user32.LockWorkStation()
        return "Locking the PC."

    # ---- dispatch ---------------------------------------------------------
    def run(self, name: str, args: dict[str, Any] | None = None) -> str:
        args = args or {}
        fn = getattr(self, name, None)
        if not callable(fn) or name.startswith("_"):
            return f"Unknown tool: {name}"
        try:
            if name == "open_app":
                return fn(str(args.get("name", "")))
            if name == "close_app":
                return fn(str(args.get("name", "")))
            if name == "web_search":
                return fn(str(args.get("query", "")))
            if name == "play_media":
                return fn(str(args.get("query", "")), args.get("service"))
            if name == "read_clipboard":
                return fn()
            if name == "screen_text":
                return fn()
            if name == "screenshot":
                return fn()
            if name == "volume":
                return fn(str(args.get("action", "")))
            if name == "media":
                return fn(str(args.get("action", "")))
            if name == "set_timer":
                return fn(float(args.get("minutes", 5)), str(args.get("label", "Timer")))
            if name == "add_note":
                return fn(str(args.get("text", "")))
            if name == "list_notes":
                return fn()
            if name == "system_info":
                return fn()
            if name == "open_path":
                return fn(str(args.get("path", "")))
            if name == "lock_pc":
                return fn()
            return f"Tool {name} has no dispatcher."
        except Exception as exc:  # noqa: BLE001 - tool errors must not crash Nova
            return f"{name} failed: {exc}"


TOOL_SPECS = """Available tools (call with JSON):
- open_app {"name": "chrome"}            open an app or website
- close_app {"name": "chrome"}           close a running app
- web_search {"query": "..."}            search the web in the browser
- play_media {"query": "...", "service": "youtube|ytmusic|spotify"}
- read_clipboard {}                      read what is copied
- screen_text {}                         OCR the current screen
- screenshot {}                          save a screenshot
- volume {"action": "up|down|mute"}
- media {"action": "play|pause|next|previous"}
- set_timer {"minutes": 5, "label": "Tea"}
- add_note {"text": "..."} / list_notes {}
- system_info {}                         CPU/RAM/disk summary
- open_path {"path": "C:/..."}           open a file or folder
- lock_pc {}                             lock Windows
"""
