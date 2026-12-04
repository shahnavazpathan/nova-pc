"""Local HTTP server + JSON API for the Nova window.

Binds to 127.0.0.1 only. The UI is plain HTML/CSS/JS served from assets/www.
"""
from __future__ import annotations

import json
import mimetypes
import queue
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .. import __version__
from ..agent import Agent
from ..config import Config, DEFAULTS
from ..llm import LLM
from ..memory import Memory
from ..tools import Tools
from ..voice import Listener, Speaker, WakeWord


def _resource_root() -> Path:
    """Folder that holds assets/ — bundle root when frozen by PyInstaller."""
    bundled = getattr(sys, "_MEIPASS", None)
    if bundled:
        return Path(bundled)
    return Path(__file__).resolve().parent.parent.parent


WWW = _resource_root() / "assets" / "www"


class Core:
    """Owns the assistant objects and the SSE subscriber list."""

    def __init__(self, config: Config) -> None:
        self.config = config
        self.memory = Memory()
        self._clients: list[queue.Queue] = []
        self._clients_lock = threading.Lock()
        self.send_lock = threading.Lock()

        self.tools = Tools(config, self.memory, on_event=self.emit)
        self.llm = LLM(config)
        self.agent = Agent(config, self.memory, self.tools, self.llm, on_event=self.emit)
        self.speaker = Speaker(rate=int(config.get("voice.rate", 0)))
        self.listener = Listener(str(config.get("voice.stt_model", "base.en")))
        self.wake = WakeWord(self._on_wake)
        self.shutdown_event = threading.Event()

    def client_count(self) -> int:
        with self._clients_lock:
            return len(self._clients)

    # ---- events -----------------------------------------------------------
    def emit(self, event: dict[str, Any]) -> None:
        event = {"time": time.time(), **event}
        with self._clients_lock:
            dead = []
            for q in self._clients:
                try:
                    q.put_nowait(event)
                except queue.Full:
                    dead.append(q)
            for q in dead:
                self._clients.remove(q)

    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=200)
        with self._clients_lock:
            self._clients.append(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self._clients_lock:
            if q in self._clients:
                self._clients.remove(q)

    def _on_wake(self) -> None:
        self.emit({"type": "wake", "text": "Wake word heard"})
        try:
            import winsound

            winsound.Beep(880, 120)
        except Exception:
            pass

    # ---- actions ----------------------------------------------------------
    def send(self, text: str) -> dict[str, Any]:
        with self.send_lock:
            result = self.agent.handle(text)
        if self.config.get("voice.tts", True) and result.get("provider") != "error":
            reply = str(result.get("reply", ""))
            if 0 < len(reply) <= 600:
                self.speaker.say(reply)
        return result

    def confirm(self, ok: bool) -> dict[str, Any]:
        with self.send_lock:
            result = self.agent.confirm(ok)
        if self.config.get("voice.tts", True) and result.get("provider") != "error":
            self.speaker.say(str(result.get("reply", "")))
        return result

    # ---- state ------------------------------------------------------------
    def state(self) -> dict[str, Any]:
        history = self.memory.history(100)
        status = self.agent.status()
        return {
            "name": self.config.name,
            "theme": self.config.get("theme", "dark"),
            "provider": self.config.get("provider", "auto"),
            "model": self.config.get("model"),
            "ollama_url": self.config.get("ollama_url"),
            "online": {
                "enabled": bool(self.config.get("online.enabled")),
                "base_url": self.config.get("online.base_url"),
                "model": self.config.get("online.model"),
                "has_key": bool(self.config.get("online.api_key")),
            },
            "safe_mode": bool(self.config.get("safe_mode", True)),
            "search_engine": self.config.get("search_engine"),
            "music_service": self.config.get("music_service"),
            "personality": self.config.get("personality"),
            "voice": {
                "tts": bool(self.config.get("voice.tts", True)),
                "rate": self.config.get("voice.rate", 0),
                "stt_model": self.config.get("voice.stt_model"),
                "stt_ready": Listener.available(),
                "wake_ready": WakeWord.available(),
                "wake_on": bool(self.config.get("voice.wake_word", False)),
            },
            "models": status.get("models", []),
            "status": status,
            "pending": self.agent.pending is not None,
            "history": history,
            "notes": self.memory.notes(50),
        }

    def patch_settings(self, patch: dict[str, Any]) -> dict[str, Any]:
        clean = _filter_patch(patch, DEFAULTS)
        self.config.update(clean)
        self.config.save()
        if "voice.rate" in _flatten(clean):
            self.speaker.rate = int(self.config.get("voice.rate", 0))
        if "voice.stt_model" in _flatten(clean):
            self.listener.model_size = str(self.config.get("voice.stt_model", "base.en"))
        self.emit({"type": "settings", "text": "Settings saved"})
        return self.state()


def _filter_patch(patch: Any, defaults: Any) -> Any:
    if not isinstance(patch, dict) or not isinstance(defaults, dict):
        return {}
    out: dict[str, Any] = {}
    for key, value in patch.items():
        if key not in defaults:
            continue
        if isinstance(defaults[key], dict) and isinstance(value, dict):
            out[key] = _filter_patch(value, defaults[key])
        else:
            out[key] = value
    return out


def _flatten(data: dict, prefix: str = "") -> set[str]:
    out: set[str] = set()
    for key, value in data.items():
        name = f"{prefix}.{key}" if prefix else key
        out.add(name)
        if isinstance(value, dict):
            out |= _flatten(value, name)
    return out


class Handler(BaseHTTPRequestHandler):
    core: Core
    server_version = f"NovaPC/{__version__}"

    def log_message(self, fmt: str, *args: Any) -> None:  # keep the console clean
        pass

    # ---- helpers ----------------------------------------------------------
    def _json(self, data: Any, status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _error(self, message: str, status: int = 400) -> None:
        self._json({"ok": False, "error": message}, status)

    def _body(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length else b"{}"
            data = json.loads(raw.decode("utf-8") or "{}")
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _static(self, path: str) -> None:
        if path in ("", "/"):
            path = "/index.html"
        target = (WWW / urllib.parse.unquote(path).lstrip("/")).resolve()
        try:
            target.relative_to(WWW.resolve())
        except ValueError:
            self._error("forbidden", 403)
            return
        if not target.is_file():
            self._error("not found", 404)
            return
        ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if target.suffix in (".js", ".css", ".html"):
            ctype += "; charset=utf-8"
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    # ---- routes -----------------------------------------------------------
    def do_GET(self) -> None:  # noqa: N802
        path = urllib.parse.urlparse(self.path).path
        try:
            if path == "/api/state":
                self._json(self.core.state())
            elif path == "/api/models":
                self._json({"models": self.core.llm.local_models(), **self.core.agent.status()})
            elif path == "/api/events":
                self._events()
            elif path == "/api/ping":
                self._json({"ok": True, "app": "nova-pc"})
            else:
                self._static(path)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:  # noqa: BLE001
            self._error(str(exc), 500)

    def do_POST(self) -> None:  # noqa: N802
        path = urllib.parse.urlparse(self.path).path
        try:
            data = self._body()
            if path == "/api/send":
                text = str(data.get("text", "")).strip()
                if not text:
                    self._error("empty message")
                    return
                self._json({"ok": True, **self.core.send(text)})
            elif path == "/api/confirm":
                self._json({"ok": True, **self.core.confirm(bool(data.get("ok")))})
            elif path == "/api/settings":
                patch = data.get("patch") if isinstance(data.get("patch"), dict) else data
                self._json({"ok": True, "state": self.core.patch_settings(patch)})
            elif path == "/api/notes":
                text = str(data.get("text", "")).strip()
                if not text:
                    self._error("empty note")
                    return
                note_id = self.core.memory.add_note(text)
                self._json({"ok": True, "id": note_id, "notes": self.core.memory.notes(50)})
            elif path == "/api/notes/delete":
                ok = self.core.memory.delete_note(int(data.get("id", 0)))
                self._json({"ok": ok, "notes": self.core.memory.notes(50)})
            elif path == "/api/clear":
                self.core.memory.clear_chat()
                self._json({"ok": True})
            elif path == "/api/shutdown":
                self.core.shutdown_event.set()
                self._json({"ok": True})
            elif path == "/api/tts":
                self.core.speaker.say(str(data.get("text", "")))
                self._json({"ok": True})
            elif path == "/api/listen":
                seconds = float(data.get("seconds", 5))
                text, err = self.core.listener.record_and_transcribe(max(1.0, min(20.0, seconds)))
                self._json({"ok": not err, "text": text, "error": err})
            elif path == "/api/wake":
                on = bool(data.get("on"))
                if on:
                    msg = self.core.wake.start()
                    self.core.config.set("voice.wake_word", True)
                    self.core.config.save()
                    self._json({"ok": msg == "listening", "message": msg})
                else:
                    self.core.wake.stop()
                    self.core.config.set("voice.wake_word", False)
                    self.core.config.save()
                    self._json({"ok": True, "message": "stopped"})
            else:
                self._error("not found", 404)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:  # noqa: BLE001
            self._error(str(exc), 500)

    # ---- SSE --------------------------------------------------------------
    def _events(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        self.close_connection = True
        q = self.core.subscribe()
        try:
            self.wfile.write(b": connected\n\n")
            self.wfile.flush()
            while True:
                try:
                    event = q.get(timeout=5)
                    payload = json.dumps(event, ensure_ascii=False)
                    self.wfile.write(f"data: {payload}\n\n".encode("utf-8"))
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            self.core.unsubscribe(q)


class NovaServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address: tuple[str, int], core: Core) -> None:
        self.core = core
        handler = type("BoundHandler", (Handler,), {"core": core})
        super().__init__(address, handler)


def serve(core: Core, port: int) -> NovaServer:
    server = NovaServer(("127.0.0.1", port), core)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server
