# Nova PC

[![Latest release](https://img.shields.io/github/v/release/shahnavazpathan/nova-pc)](https://github.com/shahnavazpathan/nova-pc/releases)

A small, local-first desktop assistant for Windows — chat, voice and real PC actions.
It reuses the dark chat look of [pocket-ai](https://github.com/shahnavazpathan/pocket-ai),
but runs natively on Windows with Python and a local LLM.

Built to stay light on an **i5-3330S / 8 GB RAM / Intel HD 2500** machine, so a
1–3B local model still fits.

## What it can do

- **Four tabs** — **Chat**, **Apps**, **Models** and **Settings**. Everything works from
  the UI; no typed commands needed.
- **Multi-chat** — the top-left **+** starts a new chat; click the title for chat history,
  switch chats or delete one. Deleting all chats lives in Settings.
- **Chat** with a local model through [Ollama](https://ollama.com), or an optional online
  fallback (OpenCode Zen, FreeLLMAPI, Groq, OpenRouter, OpenAI or any OpenAI-compatible endpoint).
- **Apps tab** — lists every installed app Windows knows about (including **Metrolist** and
  **OpenCode**), with search, one-tap open and quick actions (volume, media, screenshot,
  timer, lock).
- **Models tab** — shows free RAM and free storage, recommends a local model that fits this
  PC, and pulls/installs it through Ollama in one click.
- **Online keys** — paste an **OpenCode app key** or a **FreeLLMAPI universal key**, test
  the connection and switch provider presets.
- **Open / close apps** by name, web search, play YouTube / YouTube Music / Spotify.
- **Read the clipboard**, take screenshots, OCR the screen.
- **Volume and media keys**, timers with an alarm, notes, system info, lock the PC.
- **Speak replies** with the built-in Windows voice (no download).
- **Optional voice input** (`faster-whisper`) and **optional “Hey Nova” wake word**
  (`openWakeWord`).
- **Confirmation** before closing apps or locking Windows.

Typed commands ("open chrome", "volume up", "play Kesariya") are still handled by a regex
router instantly — no model needed. Everything else goes to the LLM.

## Requirements

- Windows 10 or 11
- Python 3.10+ (tested on 3.12) — only when running from source; the exe and
  installer bundle Python
- Microsoft Edge (used for the small app window; falls back to the default browser)
- Ollama for chat / LLM commands (optional, but recommended)

No Python packages are required for the base app. Voice, wake word and OCR are optional.

## Download (Windows)

Get the latest build from [Releases](https://github.com/shahnavazpathan/nova-pc/releases):

| Asset | What it is |
|---|---|
| `NovaPC-Setup-x.y.z.exe` | Installer. Per-user, no admin prompt. Start-menu shortcut + uninstaller. |
| `NovaPC.exe` | Portable single file. Double-click to run; no install, no Python needed. |
| `nova-pc-vx.y.z.zip` | Source code. |
| `*.sha256` | SHA-256 checksums for the downloads. |

The exe files are **not code-signed**, so Windows SmartScreen may show
“Windows protected your PC” on first run. Click **More info → Run anyway**, or
build from source and verify the checksum first. See
[Versioning and code signing](#versioning-and-code-signing).

Settings, chat history and notes always live in `%APPDATA%\NovaPC`, so the
portable exe can be moved or replaced without losing them. Ollama is not bundled.

## Run from source

```bat
git clone https://github.com/shahnavazpathan/nova-pc.git
cd nova-pc
python -m nova
```

A small Edge app window opens with **Chat**, **Apps**, **Models** and **Settings** tabs.
Without Ollama, the quick commands, app launcher and system cards still work, and the
Models tab tells you how to set up a model.

Close the window (or **Settings → Quit Nova**) and the local server stops after
about 20 seconds.

### Add a local model

1. Open the **Models** tab. Nova shows free RAM, free storage and the model it recommends
   for this PC (usually **Qwen2.5 1.5B**).
2. Install [Ollama](https://ollama.com/download) if it is not running, then press
   **Install** next to a model. Nova pulls it with Ollama and selects it.
3. Or pull a small model manually:

   ```bat
   ollama pull qwen2.5:1.5b
   ```

   Other good choices on this hardware: `llama3.2:1b`, `qwen2.5:3b`, `llama3.2:3b`.
4. Press the refresh button on the Models tab.

Expect roughly 2–6 tokens/second on a 4-core CPU. Short commands feel fine;
long conversations will be slow. Avoid 7B+ models on 8 GB RAM.

### Online mode (optional)

Open **Models → Online mode**, pick a provider and paste its key:

| Provider | Base URL | Key |
|---|---|---|
| **OpenCode Zen** | `https://opencode.ai/inference/openai/v1` | OpenCode app key (`sk-…`); default model `deepseek-v4.1-flash-free` |
| **FreeLLMAPI** (local router) | `http://127.0.0.1:3001/v1` | FreeLLMAPI universal key (`freellmapi-…`); start the FreeLLMAPI app first (port `31415` is also probed) |
| **Groq** / **OpenRouter** / **OpenAI** / **Custom** | preset or your own | provider key |

Press **Test connection** to check the key, then **Save online** and enable the toggle.
The key is stored only in `%APPDATA%\NovaPC\config.json` on this PC.

## Voice (optional)

| Feature | Install | Notes |
|---|---|---|
| Spoken replies | nothing | Windows SAPI voice, works immediately |
| Speech input | `pip install faster-whisper sounddevice` | 5–6 s push-to-talk via the mic button |
| Wake word | `pip install openwakeword sounddevice` | say “Hey Nova”; enable on the Voice tab |

Speech recognition downloads the selected Whisper model on first use
(`tiny.en` / `base.en` / `small.en`).

### OCR screen reading (optional)

```bat
pip install pillow pytesseract
```

Also install [Tesseract OCR for Windows](https://github.com/UB-Mannheim/tesseract/wiki)
and make sure `tesseract.exe` is on `PATH`.

## Commands

Type these in the chat, or say them with voice input:

| Say / type | Action |
|---|---|
| `open chrome` / `open notepad` | launch an app |
| `close chrome` | close an app (asks first) |
| `search for best laptops` | web search |
| `play Kesariya on YouTube` | play media |
| `volume up` / `volume down` / `mute` | volume keys |
| `pause` / `next` / `previous` | media keys |
| `set a timer for 10 minutes` | timer with beep + notification |
| `note that I parked on level 2` | save a note |
| `my notes` | list notes |
| `what's in my clipboard?` | read clipboard |
| `take a screenshot` | save to `Pictures\Nova` |
| `what's on my screen?` | OCR the screen |
| `system info` | CPU / RAM / disk |
| `lock the pc` | lock Windows (asks first) |

Anything else goes to the model, which can call the same tools through JSON.

## CLI mode

```bat
python -m nova --cli
```

Commands: `/help`, `/clear`, `/notes`, `/status`, `/quit`.

## Configuration

Created on first run at:

```
%APPDATA%\NovaPC\config.json
```

Chat history, notes and facts live in `%APPDATA%\NovaPC\nova.db`.
See [`config.example.json`](config.example.json) for every setting.

Useful options:

- `name` — assistant name shown in the UI
- `provider` — `auto` (local then online), `ollama`, `openai`
- `model` — Ollama model tag (default `qwen2.5:1.5b`)
- `online.preset` — `opencode`, `freellmapi`, `groq`, `openrouter`, `openai`, `custom`
- `online.base_url` / `online.model` / `online.api_key` — online endpoint and key
- `voice.tts` — speak replies
- `voice.stt_model` — `tiny.en`, `base.en`, `small.en`
- `safe_mode` — require confirmation for close / lock

## Privacy and safety

- The server binds to **127.0.0.1** only.
- Chats, notes and settings never leave the PC unless you enable the online
  fallback or ask Nova to search / play something online.
- `close_app` and `lock_pc` ask for confirmation while `safe_mode` is on.
- Nova refuses to kill Windows-critical processes (`explorer.exe`, `svchost.exe`, …).
- No telemetry, no accounts.

## Project layout

```
run_nova.py     entry point used by the portable exe / installer
nova/
  app.py        launcher (Edge app window or CLI)
  agent.py      fast router + LLM JSON tool loop + confirmations
  llm.py        Ollama and OpenAI-compatible clients (stdlib only)
  models.py     local model catalog, fit scoring and recommendations
  providers.py  online provider presets (OpenCode Zen, FreeLLMAPI, …)
  apps.py       installed-app discovery and launch/close
  system.py     RAM, disk and CPU stats
  tools.py      Windows actions
  voice.py      SAPI TTS, optional Whisper / wake word
  memory.py     SQLite multi-chat history, notes, facts
  config.py     config defaults and %APPDATA% paths
  ui/server.py  local HTTP server + SSE events
assets/www/     chat UI (HTML/CSS/JS, pocket-ai look)
assets/         app icon
installer/      Inno Setup script for the Windows installer
scripts/        run.bat, Nova.vbs, install.ps1, build_windows.ps1
```

## Build the Windows binaries

```powershell
python -m pip install pyinstaller
powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1
```

Outputs `dist\NovaPC.exe` and `dist\NovaPC-Setup-<version>.exe`, each with a
`.sha256` file. The installer step needs
[Inno Setup 6](https://jrsoftware.org/isinfo.php); add `-SkipInstaller` to build
only the portable exe. Pushing a `v*` tag builds and publishes both through
GitHub Actions.

## Versioning and code signing

Nova follows [Semantic Versioning](https://semver.org/) (`MAJOR.MINOR.PATCH`).
`0.x` means public alpha: features and settings can still change. `1.0.0` will
be the first stable release, after Ollama chat and voice input have had wider
testing. Patch releases such as `0.1.1` are fixes and packaging updates; minor
releases such as `0.2.0` add features.

Windows does **not** require a signature for an exe to run — unlike Android,
which refuses to install unsigned APKs. Signing only removes the “Unknown
publisher” SmartScreen warning, and doing that for other PCs needs a trusted
code-signing certificate. Self-signed certificates only help on the PC that
created them.

Signing is optional and off by default. To sign local builds, point the build
script at a `.pfx` containing a trusted code-signing certificate:

```powershell
$env:NOVAPC_SIGN_PFX = "C:\path\to\codesign.pfx"
$env:NOVAPC_SIGN_PASSWORD = "certificate-password"
powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1
```

For GitHub Actions, add two repository secrets:

- `WINDOWS_CERT_PFX_BASE64` — base64 of the `.pfx` file
- `WINDOWS_CERT_PASSWORD` — its password

If they are absent, releases stay unsigned. The workflow signs the portable exe
first, then the installer, and verifies both with `signtool`. Hardware-token EV
certificates need a different setup and are not supported by this script.

## Troubleshooting

- **SmartScreen says “Windows protected your PC”** — the exe is unsigned; click
  More info → Run anyway, or build from source.
- **“No local models found” / “Ollama is not running”** — install Ollama, run
  `ollama pull qwen2.5:1.5b`, then press refresh on the Models tab.
- **FreeLLMAPI test fails** — start the FreeLLMAPI desktop app/router first and check
  its key; Nova probes ports `3001` and `31415`.
- **Port already in use** — Nova automatically tries the next port.
- **No Edge** — the UI opens in the default browser instead.
- **`python` not found** — try `py -3.12 -m nova`, or use `scripts\run.bat`.
- **Speech input error** — install the optional packages and check the microphone
  privacy setting in Windows.
- **Slow replies** — use a smaller model, lower context (`num_ctx`), or close
  other apps. A 3B model on this CPU is not instant.

## License

MIT. The UI styling is adapted from **pocket-ai** (MIT) — see [NOTICE](NOTICE).
