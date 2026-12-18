"""Entry point: opens Nova in a small Edge app window (or a CLI)."""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
import webbrowser

from . import __version__
from .config import Config
from .ui.server import Core, serve


def _edge_path() -> str | None:
    exe = shutil.which("msedge")
    if exe:
        return exe
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Edge\Application\msedge.exe"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


def open_window(url: str) -> None:
    edge = _edge_path()
    if edge:
        subprocess.Popen(
            [
                edge,
                f"--app={url}",
                "--window-size=470,860",
                "--window-position=120,60",
                "--no-first-run",
                "--disable-features=msEdgeSidebarV2",
            ],
            close_fds=True,
        )
        return
    webbrowser.open(url)


def run_cli(core: Core) -> int:
    cfg = core.config
    status = core.agent.status()
    model = cfg.get("model")
    print(f"{cfg.name} - local desktop assistant")
    if status.get("ollama"):
        print(f"Model: {model} (Ollama ready)")
    else:
        print("No Ollama models found. Fast commands still work.")
        print("  Install Ollama, then: ollama pull qwen2.5:1.5b")
    if status.get("online"):
        print(f"Online fallback: {status.get('online_model')}")
    print("Type /help for commands, /quit to exit.\n")

    while True:
        try:
            text = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not text:
            continue
        if text in ("/quit", "/exit", "quit", "exit"):
            return 0
        if text == "/help":
            print(
                "  /clear   forget this chat\n"
                "  /notes   list notes\n"
                "  /status  model + voice status\n"
                "  /quit    exit\n"
                "Anything else is sent to Nova.\n"
            )
            continue
        if text == "/clear":
            core.memory.clear_chat()
            print("Chat cleared.\n")
            continue
        if text == "/notes":
            print(core.tools.list_notes(), "\n")
            continue
        if text == "/status":
            st = core.agent.status()
            print(f"  model: {st.get('model')}  ollama: {st.get('ollama')}  online: {st.get('online')}")
            print(f"  tts: {cfg.get('voice.tts')}  stt ready: {core.listener.available()}\n")
            continue

        result = core.send(text)
        print(f"{cfg.name}: {result.get('reply', '')}\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="nova", description="Nova PC — local desktop assistant")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--cli", action="store_true", help="run in the terminal instead of a window")
    parser.add_argument("--no-window", action="store_true", help="serve the UI but don't open Edge")
    parser.add_argument("--port", type=int, default=0, help="port (default: from config / 8765)")
    parser.add_argument("--name", help="override the assistant name for this run")
    args = parser.parse_args(argv)

    config = Config()
    if args.name:
        config.set("name", args.name.strip() or "Nova")
    core = Core(config)

    if args.cli:
        return run_cli(core)

    wanted = args.port or int(config.get("ui.port", 8765))
    server = None
    port = wanted
    for candidate in range(wanted, wanted + 12):
        try:
            server = serve(core, candidate)
            port = candidate
            break
        except OSError:
            continue
    if server is None:
        print(f"Could not bind a port near {wanted}. Close the other Nova window and retry.")
        return 1

    url = f"http://127.0.0.1:{port}/"
    config.set("ui.port", port)
    config.save()
    print(f"{config.name} is running at {url}")
    print("Close the window (or Settings > Quit Nova) to stop.")
    if not args.no_window:
        open_window(url)

    seen_client = False
    idle_since: float | None = None
    try:
        while not core.shutdown_event.is_set():
            time.sleep(0.5)
            if core.client_count() > 0:
                seen_client = True
                idle_since = None
            elif seen_client:
                idle_since = idle_since or time.time()
                if time.time() - idle_since > 10:
                    break
    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        server.shutdown()
        core.speaker.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
