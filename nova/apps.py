"""Installed-app discovery for Nova.

Windows keeps every normal application in the Start-menu database. `Get-StartApps`
returns both classic Win32 apps and packaged/UWP apps, including apps installed
for other users. Desktop shortcuts are added as a fallback, so portable apps
such as Metrolist show up too.

The index is cached because PowerShell takes a second or two to start. The cache
is refreshed on demand from the Apps tab.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import threading
import time
import urllib.parse
import webbrowser
from pathlib import Path

CREATE_NO_WINDOW = 0x08000000

# Core Windows apps. Third-party apps come from Start-menu discovery, so a fresh
# install does not advertise software that is not installed.
STATIC_APPS: list[dict] = [
    {"name": "Google Chrome", "target": "chrome.exe", "aliases": ["chrome"], "process": "chrome.exe"},
    {"name": "Microsoft Edge", "target": "msedge.exe", "aliases": ["edge"], "process": "msedge.exe"},
    {"name": "Firefox", "target": "firefox.exe", "aliases": ["firefox"], "process": "firefox.exe"},
    {"name": "Brave", "target": "brave.exe", "aliases": ["brave"], "process": "brave.exe"},
    {"name": "Notepad", "target": "notepad.exe", "aliases": [], "process": "notepad.exe"},
    {"name": "Calculator", "target": "calc.exe", "aliases": ["calc"], "process": "CalculatorApp.exe"},
    {"name": "Paint", "target": "mspaint.exe", "aliases": ["ms paint"], "process": "mspaint.exe"},
    {"name": "File Explorer", "target": "explorer.exe", "aliases": ["explorer", "files"], "process": "explorer.exe"},
    {"name": "Command Prompt", "target": "cmd.exe", "aliases": ["cmd"], "process": "cmd.exe"},
    {"name": "PowerShell", "target": "powershell.exe", "aliases": [], "process": "powershell.exe"},
    {"name": "Windows Terminal", "target": "wt.exe", "aliases": ["terminal"], "process": "WindowsTerminal.exe"},
    {"name": "Settings", "target": "ms-settings:", "aliases": ["windows settings"], "process": "SystemSettings.exe"},
    {"name": "Task Manager", "target": "taskmgr.exe", "aliases": [], "process": "Taskmgr.exe"},
    {"name": "Snipping Tool", "target": "snippingtool.exe", "aliases": ["snip"], "process": "SnippingTool.exe"},
    {"name": "Camera", "target": "microsoft.windows.camera:", "aliases": [], "process": "WindowsCamera.exe"},
    {"name": "Photos", "target": "ms-photos:", "aliases": [], "process": "Microsoft.Photos.exe"},
    {"name": "Control Panel", "target": "control.exe", "aliases": [], "process": "control.exe"},
    {"name": "Device Manager", "target": "devmgmt.msc", "aliases": [], "process": "mmc.exe"},
    {"name": "Microsoft Store", "target": "ms-windows-store:", "aliases": ["store"], "process": "WinStore.App.exe"},
    {"name": "Xbox", "target": "xbox:", "aliases": [], "process": "XboxPcApp.exe"},
]

# Aliases still work even if an app is not in the Start menu (for example when
# running from a restricted shell). They also power natural-language routing.
APP_ALIASES: dict[str, str] = {
    "chrome": "chrome.exe",
    "google chrome": "chrome.exe",
    "edge": "msedge.exe",
    "microsoft edge": "msedge.exe",
    "firefox": "firefox.exe",
    "brave": "brave.exe",
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "paint": "mspaint.exe",
    "wordpad": "write.exe",
    "explorer": "explorer.exe",
    "file explorer": "explorer.exe",
    "files": "explorer.exe",
    "cmd": "cmd.exe",
    "command prompt": "cmd.exe",
    "powershell": "powershell.exe",
    "terminal": "wt.exe",
    "windows terminal": "wt.exe",
    "settings": "ms-settings:",
    "task manager": "taskmgr.exe",
    "vscode": "code.cmd",
    "vs code": "code.cmd",
    "visual studio code": "code.cmd",
    "spotify": "spotify:",
    "whatsapp": "whatsapp:",
    "telegram": "telegram:",
    "discord": "discord:",
    "steam": "steam://open/main",
    "epic": "com.epicgames.launcher:",
    "epic games": "com.epicgames.launcher:",
    "vlc": "vlc.exe",
    "obs": "obs64.exe",
    "snipping tool": "snippingtool.exe",
    "camera": "microsoft.windows.camera:",
    "photos": "ms-photos:",
    "word": "winword.exe",
    "excel": "excel.exe",
    "powerpoint": "powerpnt.exe",
    "store": "ms-windows-store:",
    "xbox": "xbox:",
    "control panel": "control.exe",
    "device manager": "devmgmt.msc",
    "metrolist": "metrolist",
    "opencode": "opencode",
}

PROCESS_ALIASES: dict[str, str] = {
    "chrome": "chrome.exe",
    "google chrome": "chrome.exe",
    "edge": "msedge.exe",
    "microsoft edge": "msedge.exe",
    "firefox": "firefox.exe",
    "brave": "brave.exe",
    "notepad": "notepad.exe",
    "calculator": "CalculatorApp.exe",
    "calc": "CalculatorApp.exe",
    "paint": "mspaint.exe",
    "wordpad": "write.exe",
    "cmd": "cmd.exe",
    "powershell": "powershell.exe",
    "terminal": "WindowsTerminal.exe",
    "windows terminal": "WindowsTerminal.exe",
    "settings": "SystemSettings.exe",
    "vscode": "Code.exe",
    "vs code": "Code.exe",
    "visual studio code": "Code.exe",
    "spotify": "Spotify.exe",
    "whatsapp": "WhatsApp.exe",
    "telegram": "Telegram.exe",
    "discord": "Discord.exe",
    "steam": "steam.exe",
    "vlc": "vlc.exe",
    "obs": "obs64.exe",
    "word": "WINWORD.EXE",
    "excel": "EXCEL.EXE",
    "powerpoint": "POWERPNT.EXE",
    "task manager": "Taskmgr.exe",
    "metrolist": "Metrolist.exe",
}

WEB_SHORTCUTS: dict[str, str] = {
    "youtube": "https://www.youtube.com",
    "gmail": "https://mail.google.com",
    "google": "https://www.google.com",
    "maps": "https://maps.google.com",
    "github": "https://github.com",
    "chatgpt": "https://chatgpt.com",
}


def _norm(value: str) -> str:
    value = value.lower().strip()
    for junk in (" (x64)", " (x86)", " (64-bit)", " (32-bit)", " - shortcut"):
        value = value.replace(junk, "")
    return "".join(ch for ch in value if ch.isalnum() or ch in " .+-_")


def _app_id(name: str) -> str:
    digest = hashlib.sha1(name.lower().encode("utf-8", "replace")).hexdigest()[:12]
    return f"app-{digest}"


def _looks_like_document(app_id: str) -> bool:
    suffix = Path(app_id).suffix.lower()
    if suffix in {".chm", ".url", ".htm", ".html", ".pdf", ".txt", ".md", ".ini", ".log"}:
        return True
    try:
        if app_id and (os.path.isabs(app_id) or ":" in app_id) and Path(app_id).is_dir():
            return True
    except Exception:
        pass
    return False


def _excluded_name(name: str) -> bool:
    low = name.lower()
    if not low or low in {"nova pc", "nova"}:
        return True
    return any(
        token in low
        for token in (
            "uninstall",
            "documentation",
            "release notes",
            "revision history",
            "readme",
            "license",
            "example scripts",
            "manual",
            "faq",
            "website",
        )
    )


def _start_apps() -> list[dict]:
    if os.name != "nt":
        return []
    command = (
        "[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
        "Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress"
    )
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=12,
            creationflags=CREATE_NO_WINDOW,
        )
        raw = (proc.stdout or "").strip()
        if not raw:
            return []
        data = json.loads(raw)
        if isinstance(data, dict):
            data = [data]
        if not isinstance(data, list):
            return []
    except Exception:
        return []

    out: list[dict] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        name = str(item.get("Name") or "").strip()
        app_id = str(item.get("AppID") or "").strip()
        if _excluded_name(name) or not app_id or _looks_like_document(app_id):
            continue
        path_like = "\\" in app_id or "/" in app_id
        if path_like and ":" in app_id and not app_id.lower().startswith("shell:"):
            if not Path(app_id).exists():
                continue
            launch = app_id
            kind = "path"
            process = Path(app_id).name
        else:
            launch = f"shell:AppsFolder\\{app_id}"
            kind = "start"
            process = f"{name}.exe"
        out.append(
            {
                "name": name,
                "launch": launch,
                "kind": kind,
                "source": "start",
                "process": process,
            }
        )
    return out


def _desktop_shortcuts() -> list[dict]:
    if os.name != "nt":
        return []
    folders = [
        Path.home() / "Desktop",
        Path(os.environ.get("PUBLIC", "C:\\Users\\Public")) / "Desktop",
    ]
    out: list[dict] = []
    seen: set[str] = set()
    for folder in folders:
        try:
            entries = list(os.scandir(folder))
        except Exception:
            continue
        for entry in entries[:800]:
            try:
                if not entry.is_file(follow_symlinks=False):
                    continue
            except Exception:
                continue
            path = Path(entry.path)
            if path.suffix.lower() not in {".lnk", ".url"}:
                continue
            name = path.stem.strip()
            if _excluded_name(name) or _norm(name) in seen:
                continue
            seen.add(_norm(name))
            out.append(
                {
                    "name": name,
                    "launch": str(path),
                    "kind": "shortcut",
                    "source": "desktop",
                    "process": f"{name}.exe",
                }
            )
    return out


def _special_static() -> list[dict]:
    out: list[dict] = []
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    candidates = [
        ("Metrolist", local / "Programs" / "Metrolist" / "app" / "Metrolist.exe"),
        ("OpenCode", local / "Programs" / "opencode" / "opencode.exe"),
        ("FreeLLMAPI", local / "Programs" / "FreeLLMAPI" / "FreeLLMAPI.exe"),
    ]
    for name, path in candidates:
        if path.is_file():
            out.append(
                {
                    "name": name,
                    "launch": str(path),
                    "kind": "path",
                    "source": "installed",
                    "process": path.name,
                }
            )
    return out


class AppIndex:
    def __init__(self, ttl: float = 90.0) -> None:
        self.ttl = ttl
        self._lock = threading.Lock()
        self._apps: list[dict] = []
        self._aliases: dict[str, str] = {}
        self._by_name: dict[str, dict] = {}
        self._built = 0.0

    # ---- building ---------------------------------------------------------
    def _build(self) -> list[dict]:
        apps: list[dict] = []
        aliases: dict[str, str] = {}

        def add(record: dict) -> None:
            name = str(record.get("name") or "").strip()
            launch = str(record.get("launch") or "").strip()
            if not name or not launch or _excluded_name(name):
                return
            key = _norm(name)
            if not key or key in {_norm(a["name"]) for a in apps}:
                return
            record = {
                "id": _app_id(name),
                "name": name,
                "launch": launch,
                "kind": str(record.get("kind") or "target"),
                "source": str(record.get("source") or "installed"),
                "process": str(record.get("process") or ""),
            }
            apps.append(record)

        # Core Windows apps first, but only if the executable is actually there
        # (or it is a URI / shell target, which Windows resolves).
        for item in STATIC_APPS:
            target = str(item["target"])
            exists = (
                ":" in target
                or "://" in target
                or bool(shutil.which(target))
                or Path(os.path.expandvars(target)).exists()
            )
            if not exists:
                continue
            add(
                {
                    "name": item["name"],
                    "launch": target,
                    "kind": "target",
                    "source": "windows",
                    "process": item.get("process", ""),
                }
            )
            for alias in item.get("aliases", []):
                aliases[_norm(alias)] = target

        for item in _special_static():
            add(item)

        for item in _start_apps():
            add(item)

        for item in _desktop_shortcuts():
            add(item)

        # Add aliases for static apps and web shortcuts.
        for name, target in {**APP_ALIASES, **WEB_SHORTCUTS}.items():
            aliases.setdefault(_norm(name), target)
        for app in apps:
            aliases.setdefault(_norm(app["name"]), app["launch"])
            stem = Path(app["launch"]).stem
            if stem and not app["launch"].lower().startswith("shell:"):
                aliases.setdefault(_norm(stem), app["launch"])

        # Friendly deterministic order: installed/start apps first, then name.
        apps.sort(key=lambda a: (0 if a["source"] in {"installed", "start"} else 1, a["name"].lower()))
        self._apps = apps
        self._aliases = aliases
        self._by_name = {_norm(a["name"]): a for a in apps}
        self._built = time.time()
        return apps

    def list(self, refresh: bool = False) -> list[dict]:
        with self._lock:
            if refresh or not self._apps or (time.time() - self._built) > self.ttl:
                self._build()
            return [
                {
                    "id": a["id"],
                    "name": a["name"],
                    "source": a["source"],
                    "kind": a["kind"],
                }
                for a in self._apps
            ]

    # ---- lookup / launch --------------------------------------------------
    def find(self, query: str) -> dict | None:
        key = _norm(query)
        if not key:
            return None
        with self._lock:
            if not self._apps or (time.time() - self._built) > self.ttl:
                self._build()
            if key in self._by_name:
                return dict(self._by_name[key])
            for name, app in self._by_name.items():
                if key in name or name in key:
                    return dict(app)
            target = self._aliases.get(key)
            if target:
                return {
                    "id": _app_id(query),
                    "name": query.strip(),
                    "launch": target,
                    "kind": "target",
                    "source": "alias",
                    "process": PROCESS_ALIASES.get(key, ""),
                }
            return None

    def launch(self, query: str) -> tuple[bool, str]:
        app = self.find(query)
        target = (app or {}).get("launch") or APP_ALIASES.get(_norm(query)) or query.strip()
        if not target:
            return False, "Tell me which app to open."
        target = os.path.expandvars(os.path.expanduser(target))
        try:
            if target.lower().startswith("shell:appsfolder"):
                subprocess.Popen(
                    ["explorer.exe", target], creationflags=CREATE_NO_WINDOW, close_fds=True
                )
            elif target.lower().endswith((".lnk", ".url")) or "://" in target or target.endswith(":"):
                os.startfile(target)  # type: ignore[attr-defined]
            else:
                exe = shutil.which(target)
                if exe:
                    subprocess.Popen([exe], creationflags=CREATE_NO_WINDOW, close_fds=True)
                elif Path(target).exists():
                    os.startfile(target)  # type: ignore[attr-defined]
                else:
                    subprocess.Popen(
                        ["cmd", "/c", "start", "", target],
                        creationflags=CREATE_NO_WINDOW,
                        close_fds=True,
                    )
            return True, f"Opening {query.strip()}."
        except Exception as exc:  # noqa: BLE001
            return False, f"Could not open {query.strip()}: {exc}"

    def process_for(self, query: str) -> str | None:
        key = _norm(query)
        if key in PROCESS_ALIASES:
            return PROCESS_ALIASES[key]
        app = self.find(query)
        if not app:
            return None
        process = str(app.get("process") or "").strip()
        if process.lower().endswith(".exe"):
            return process
        launch = str(app.get("launch") or "")
        if launch.lower().endswith(".exe"):
            return Path(launch).name
        return None
