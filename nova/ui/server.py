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
from ..models import build_catalog
from ..providers import ONLINE_PRESETS, public_presets
from ..system import snapshot as system_snapshot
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
        self.apps = self.tools.apps
        self.llm = LLM(config)
        self.agent = Agent(config, self.memory, self.tools, self.llm, on_event=self.emit)
        self.speaker = Speaker(rate=int(config.get("voice.rate", 0)))
        self.listener = Listener(str(config.get("voice.stt_model", "base.en")))
        self.wake = WakeWord(self._on_wake)
        self.shutdown_event = threading.Event()

        self._system_cache: tuple[float, dict[str, Any]] = (0.0, {})
        self._system_lock = threading.Lock()
        self._status_cache: tuple[float, dict[str, Any]] = (0.0, {})
        self._catalog_cache: tuple[float, dict[str, Any]] = (0.0, {})
        self._catalog_lock = threading.Lock()
        self._pull_lock = threading.Lock()
        self._pulls: dict[str, dict[str, Any]] = {}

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

    # ---- device / models --------------------------------------------------
    def system(self, force: bool = False) -> dict[str, Any]:
        now = time.time()
        with self._system_lock:
            if force or not self._system_cache[1] or now - self._system_cache[0] > 2.0:
                self._system_cache = (now, system_snapshot())
            return dict(self._system_cache[1])

    def llm_status(self, force: bool = False) -> dict[str, Any]:
        now = time.time()
        if force or not self._status_cache[1] or now - self._status_cache[0] > 6.0:
            self._status_cache = (now, self.agent.status())
        return dict(self._status_cache[1])

    def catalog(self, refresh: bool = False) -> dict[str, Any]:
        now = time.time()
        with self._catalog_lock:
            if (
                not refresh
                and self._catalog_cache[1]
                and now - self._catalog_cache[0] < 10.0
            ):
                return self._catalog_cache[1]
            status = self.llm_status(force=refresh)
            data = build_catalog(
                status.get("models") or [],
                self.system(),
                ollama_ready=bool(status.get("ollama")),
            )
            data["online"] = {
                "enabled": bool(self.config.get("online.enabled")),
                "preset": self.config.get("online.preset"),
                "base_url": self.config.get("online.base_url"),
                "model": self.config.get("online.model"),
                "has_key": bool(self.config.get("online.api_key")),
            }
            self._catalog_cache = (now, data)
            return data

    # ---- actions ----------------------------------------------------------
    def send(self, text: str, chat_id: str | None = None) -> dict[str, Any]:
        chat = self.memory.ensure_chat(chat_id)
        with self.send_lock:
            result = self.agent.handle(text, str(chat["id"]))
        result["chat_id"] = str(chat["id"])
        if self.config.get("voice.tts", True) and result.get("provider") != "error":
            reply = str(result.get("reply", ""))
            if 0 < len(reply) <= 600:
                self.speaker.say(reply)
        return result

    def confirm(self, ok: bool, chat_id: str | None = None) -> dict[str, Any]:
        chat = self.memory.ensure_chat(chat_id)
        with self.send_lock:
            result = self.agent.confirm(ok, str(chat["id"]))
        result["chat_id"] = str(chat["id"])
        if self.config.get("voice.tts", True) and result.get("provider") != "error":
            self.speaker.say(str(result.get("reply", "")))
        return result

    # ---- chats ------------------------------------------------------------
    def _chat_bundle(self) -> dict[str, Any]:
        chat = self.memory.ensure_chat()
        return {
            "chat": chat,
            "active_chat_id": str(chat["id"]),
            "chats": self.memory.chats(),
            "history": self.memory.history(200, str(chat["id"])),
        }

    def new_chat(self, title: str = "New chat") -> dict[str, Any]:
        self.agent.pending = None
        chat = self.memory.new_chat(title)
        return {"ok": True, **self._chat_bundle(), "chat": chat}

    def select_chat(self, chat_id: str) -> dict[str, Any]:
        chat = self.memory.set_active_chat(chat_id)
        if not chat:
            return {"ok": False, "error": "That chat no longer exists."}
        self.agent.pending = None
        return {"ok": True, **self._chat_bundle()}

    def delete_chat(self, chat_id: str) -> dict[str, Any]:
        self.agent.pending = None
        self.memory.delete_chat(chat_id)
        return {"ok": True, **self._chat_bundle()}

    def clear_chat(self, chat_id: str | None = None) -> dict[str, Any]:
        self.agent.pending = None
        self.memory.clear_chat(chat_id)
        return {"ok": True, **self._chat_bundle()}

    def clear_all_chats(self) -> dict[str, Any]:
        self.agent.pending = None
        self.memory.clear_all_chats()
        return {"ok": True, **self._chat_bundle()}

    def rename_chat(self, chat_id: str, title: str) -> dict[str, Any]:
        ok = self.memory.rename_chat(chat_id, title)
        return {"ok": ok, "error": "" if ok else "Enter a title.", "chats": self.memory.chats()}

    # ---- apps -------------------------------------------------------------
    def list_apps(self, refresh: bool = False) -> dict[str, Any]:
        apps = self.apps.list(refresh=refresh)
        return {"ok": True, "apps": apps, "count": len(apps)}

    def open_app(self, name: str) -> dict[str, Any]:
        ok, message = self.apps.launch(name)
        self.emit({"type": "action", "text": message})
        return {"ok": ok, "message": message}

    def close_app(self, name: str) -> dict[str, Any]:
        message = self.tools.close_app(name)
        ok = message.startswith("Closed")
        self.emit({"type": "action", "text": message})
        return {"ok": ok, "message": message}

    def quick(self, action: str, data: dict[str, Any]) -> dict[str, Any]:
        action = (action or "").strip().lower()
        try:
            if action == "open_app":
                return self.open_app(str(data.get("name", "")))
            if action == "close_app":
                return self.close_app(str(data.get("name", "")))
            if action == "volume":
                message = self.tools.run("volume", {"action": data.get("value", "up")})
            elif action == "media":
                message = self.tools.run("media", {"action": data.get("value", "play")})
            elif action == "screenshot":
                message = self.tools.run("screenshot")
            elif action == "lock":
                message = self.tools.run("lock_pc")
            elif action == "timer":
                message = self.tools.run(
                    "set_timer",
                    {"minutes": data.get("minutes", 5), "label": data.get("label", "Timer")},
                )
            elif action == "search":
                message = self.tools.run("web_search", {"query": data.get("query", "")})
            else:
                return {"ok": False, "message": f"Unknown quick action: {action}"}
            ok = not any(
                token in message.lower()
                for token in ("could not", "don't know", "refusing", " failed", "needs ")
            )
            self.emit({"type": "action", "text": message})
            return {"ok": ok, "message": message}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "message": str(exc)}

    # ---- models -----------------------------------------------------------
    def pull_model(self, name: str) -> dict[str, Any]:
        name = (name or "").strip()
        if not name:
            return {"ok": False, "message": "Choose a model to install."}
        if not self.llm.local_ready():
            return {
                "ok": False,
                "message": "Ollama is not running. Install or start Ollama, then refresh.",
            }
        with self._pull_lock:
            current = self._pulls.get(name)
            if current and not current.get("done"):
                return {"ok": True, "message": f"{name} is already installing.", "pull": dict(current)}
            entry = {
                "name": name,
                "status": "starting",
                "percent": 0,
                "done": False,
                "ok": None,
                "message": "Starting…",
                "started": time.time(),
            }
            self._pulls[name] = entry

        def progress(info: dict[str, Any]) -> None:
            with self._pull_lock:
                live = self._pulls.get(name)
                if live is not None:
                    live.update(info)
            self.emit({"type": "model-pull", "name": name, **info})

        def run() -> None:
            try:
                self.llm.pull_model(name, progress)
                done = {
                    "status": "done",
                    "percent": 100,
                    "done": True,
                    "ok": True,
                    "message": f"{name} installed.",
                }
                with self._pull_lock:
                    self._pulls[name].update(done)
                self.emit({"type": "model-pull", "name": name, **done})
                self._catalog_cache = (0.0, {})
                self._status_cache = (0.0, {})
            except Exception as exc:  # noqa: BLE001
                failed = {
                    "status": "error",
                    "done": True,
                    "ok": False,
                    "message": str(exc),
                }
                with self._pull_lock:
                    self._pulls[name].update(failed)
                self.emit({"type": "model-pull", "name": name, **failed})

        threading.Thread(target=run, daemon=True, name="nova-model-pull").start()
        return {"ok": True, "message": f"Installing {name}…", "pull": dict(entry)}

    def pull_status(self) -> dict[str, Any]:
        with self._pull_lock:
            pulls = [dict(item) for item in self._pulls.values()]
        pulls.sort(key=lambda item: item.get("started", 0), reverse=True)
        return {"ok": True, "pulls": pulls}

    def use_model(self, name: str) -> dict[str, Any]:
        name = (name or "").strip()
        if not name:
            return {"ok": False, "message": "Choose a model first."}
        installed = self.llm.local_models()
        if name not in installed:
            return {"ok": False, "message": f"{name} is not installed yet."}
        self.config.set("model", name)
        self.config.save()
        self._catalog_cache = (0.0, {})
        self._status_cache = (0.0, {})
        self.emit({"type": "settings", "text": f"Model set to {name}"})
        return {"ok": True, "message": f"Using {name}.", "state": self.state()}

    def test_online(self, data: dict[str, Any]) -> dict[str, Any]:
        base_url = str(data.get("base_url") or self.config.get("online.base_url") or "")
        key = str(data.get("api_key") or "").strip() or str(
            self.config.get("online.api_key") or ""
        )
        model = str(data.get("model") or self.config.get("online.model") or "auto")
        preset = str(data.get("preset") or self.config.get("online.preset") or "custom")
        result = self.llm.test_online(base_url, key, model, preset)
        result["ok"] = bool(result.get("ok"))
        return result

    # ---- state ------------------------------------------------------------
    def state(self) -> dict[str, Any]:
        bundle = self._chat_bundle()
        status = self.llm_status()
        pending_action = self.agent.pending or {}
        return {
            "version": __version__,
            "name": self.config.name,
            "theme": self.config.get("theme", "dark"),
            "provider": self.config.get("provider", "auto"),
            "model": self.config.get("model"),
            "ollama_url": self.config.get("ollama_url"),
            "online": {
                "enabled": bool(self.config.get("online.enabled")),
                "preset": self.config.get("online.preset"),
                "base_url": self.config.get("online.base_url"),
                "model": self.config.get("online.model"),
                "has_key": bool(self.config.get("online.api_key")),
            },
            "presets": public_presets(),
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
            "system": self.system(),
            "status": status,
            "models": status.get("models", []),
            "pending": self.agent.pending is not None,
            "pending_tool": pending_action.get("tool"),
            "notes": self.memory.notes(50),
            **bundle,
        }

    def patch_settings(self, patch: dict[str, Any]) -> dict[str, Any]:
        clean = _filter_patch(patch, DEFAULTS)
        online_patch = clean.get("online")
        if isinstance(online_patch, dict):
            preset_id = str(online_patch.get("preset") or self.config.get("online.preset") or "custom")
            preset = ONLINE_PRESETS.get(preset_id)
            old_id = str(self.config.get("online.preset") or "")
            old = ONLINE_PRESETS.get(old_id, {})
            if preset and preset_id != "custom" and preset_id != old_id:
                base = str(online_patch.get("base_url") or "")
                if not base or base == old.get("base_url"):
                    online_patch["base_url"] = preset["base_url"]
                model = str(online_patch.get("model") or "")
                if not model or model == old.get("model"):
                    online_patch["model"] = preset["model"]
        self.config.update(clean)
        self.config.save()
        flat = _flatten(clean)
        if "voice.rate" in flat:
            self.speaker.rate = int(self.config.get("voice.rate", 0))
        if "voice.stt_model" in flat:
            self.listener.model_size = str(self.config.get("voice.stt_model", "base.en"))
        if "ollama_url" in flat or "online.preset" in flat:
            self._status_cache = (0.0, {})
            self._catalog_cache = (0.0, {})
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
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)
        try:
            if path == "/api/state":
                self._json(self.core.state())
            elif path == "/api/chats":
                self._json({"ok": True, **self.core._chat_bundle()})
            elif path == "/api/system":
                self._json({"ok": True, **self.core.system(force=True)})
            elif path == "/api/apps":
                refresh = str(query.get("refresh", ["0"])[0]).lower() in ("1", "true", "yes")
                self._json(self.core.list_apps(refresh=refresh))
            elif path == "/api/models":
                refresh = str(query.get("refresh", ["0"])[0]).lower() in ("1", "true", "yes")
                self._json({"ok": True, **self.core.catalog(refresh=refresh)})
            elif path == "/api/models/pull":
                self._json(self.core.pull_status())
            elif path == "/api/events":
                self._events()
            elif path == "/api/ping":
                self._json({"ok": True, "app": "nova-pc", "version": __version__})
            else:
                self._static(path)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:  # noqa: BLE001
            self._error(str(exc), 500)

    def do_POST(self) -> None:  # noqa: N802
        path = urllib.parse.urlparse(self.path).path
        origin = self.headers.get("Origin", "")
        if origin and not (
            origin.startswith("http://127.0.0.1:")
            or origin.startswith("http://localhost:")
        ):
            self._error("forbidden", 403)
            return
        try:
            data = self._body()
            if path == "/api/send":
                text = str(data.get("text", "")).strip()
                if not text:
                    self._error("empty message")
                    return
                self._json({"ok": True, **self.core.send(text, data.get("chat_id"))})
            elif path == "/api/confirm":
                self._json(
                    {
                        "ok": True,
                        **self.core.confirm(bool(data.get("ok")), data.get("chat_id")),
                    }
                )
            elif path == "/api/chats/new":
                self._json(self.core.new_chat(str(data.get("title") or "New chat")))
            elif path == "/api/chats/select":
                self._json(self.core.select_chat(str(data.get("id", ""))))
            elif path == "/api/chats/delete":
                self._json(self.core.delete_chat(str(data.get("id", ""))))
            elif path == "/api/chats/clear":
                self._json(self.core.clear_chat(data.get("id")))
            elif path == "/api/chats/clear-all":
                self._json(self.core.clear_all_chats())
            elif path == "/api/chats/rename":
                self._json(
                    self.core.rename_chat(str(data.get("id", "")), str(data.get("title", "")))
                )
            elif path == "/api/apps/open":
                self._json(self.core.open_app(str(data.get("name", ""))))
            elif path == "/api/apps/close":
                self._json(self.core.close_app(str(data.get("name", ""))))
            elif path == "/api/quick":
                self._json(self.core.quick(str(data.get("action", "")), data))
            elif path == "/api/models/pull":
                self._json(self.core.pull_model(str(data.get("name", ""))))
            elif path == "/api/models/use":
                self._json(self.core.use_model(str(data.get("name", ""))))
            elif path == "/api/online/test":
                self._json(self.core.test_online(data))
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
                self._json(self.core.clear_chat(data.get("id")))
            elif path == "/api/shutdown":
                self.core.shutdown_event.set()
                self._json({"ok": True})
            elif path == "/api/tts":
                self.core.speaker.say(str(data.get("text", "")))
                self._json({"ok": True})
            elif path == "/api/listen":
                seconds = float(data.get("seconds", 5))
                text, err = self.core.listener.record_and_transcribe(
                    max(1.0, min(20.0, seconds))
                )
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
