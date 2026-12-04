# Nova PC

[![Latest release](https://img.shields.io/github/v/release/shahnavazpathan/nova-pc)](https://github.com/shahnavazpathan/nova-pc/releases)

A small, local-first desktop assistant for Windows — chat, voice and real PC actions.
It reuses the dark chat look of [pocket-ai](https://github.com/shahnavazpathan/pocket-ai),
but runs natively on Windows with Python and a local LLM.

Built to stay light on an **i5-3330S / 8 GB RAM / Intel HD 2500** machine, so a
1–3B local model still fits.

## What it can do

- **Chat** with a local model through [Ollama](https://ollama.com), with an optional
  OpenAI-compatible online fallback.
- **Open / close apps**, web search, play YouTube / YouTube Music / Spotify.
- **Read the clipboard**, take screenshots, OCR the screen.
- **Volume and media keys**, timers with an alarm, notes, system info, lock the PC.
- **Speak replies** with the built-in Windows voice (no download).
- **Optional voice input** (`faster-whisper`) and **optional “Hey Nova” wake word**
  (`openWakeWord`).
- **Confirmation** before closing apps or locking Windows.

Fast commands ("open chrome", "volume up", "play Kesariya") are handled by a regex
router instantly — no model needed. Everything else goes to the LLM.

## Requirements

- Windows 10 or 11
- Python 3.10+ (tested on 3.12)
- Microsoft Edge (used for the small app window; falls back to the default browser)
- Ollama for chat / LLM commands (optional, but recommended)

No Python packages are required for the base app. Voice, wake word and OCR are optional.

## Quick start

```bat
git clone https://github.com/shahnavazpathan/nova-pc.git
cd nova-pc
python -m nova
```

A small Edge app window opens. Without Ollama, the quick commands still work and
Nova tells you how to set up a model.

Close the window (or **Settings → Quit Nova**) and the local server stops after
about 20 seconds.

### Add a local model

1. Install Ollama from <https://ollama.com/download>.
2. Pull a small model:

   ```bat
   ollama pull phi3:mini
   ```

   Other good choices on this hardware: `qwen2.5:3b`, `llama3.2:3b`.
3. In Nova: **Settings → Refresh model list → Save settings**.

Expect roughly 2–6 tokens/second on a 4-core CPU. Short commands feel fine;
long conversations will be slow. Avoid 7B+ models on 8 GB RAM.

### Online fallback (optional)

**Settings → Online fallback** → enable, set base URL, model and API key.
Any OpenAI-compatible endpoint works (Groq, OpenRouter, OpenAI). The key is stored
only in `%APPDATA%\NovaPC\config.json` on this PC.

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
- `model` — Ollama model tag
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
nova/
  app.py        launcher (Edge app window or CLI)
  agent.py      fast router + LLM JSON tool loop + confirmations
  llm.py        Ollama and OpenAI-compatible clients (stdlib only)
  tools.py      Windows actions
  voice.py      SAPI TTS, optional Whisper / wake word
  memory.py     SQLite chat, notes, facts
  config.py     config defaults and %APPDATA% paths
  ui/server.py  local HTTP server + SSE events
assets/www/     chat UI (HTML/CSS/JS, pocket-ai look)
scripts/        run.bat, Nova.vbs, install.ps1
```

## Troubleshooting

- **“No local models found”** — install Ollama, run `ollama pull phi3:mini`,
  then Settings → Refresh model list.
- **Port already in use** — Nova automatically tries the next port.
- **No Edge** — the UI opens in the default browser instead.
- **`python` not found** — try `py -3.12 -m nova`, or use `scripts\run.bat`.
- **Speech input error** — install the optional packages and check the microphone
  privacy setting in Windows.
- **Slow replies** — use a smaller model, lower context (`num_ctx`), or close
  other apps. A 3B model on this CPU is not instant.

## License

MIT. The UI styling is adapted from **pocket-ai** (MIT) — see [NOTICE](NOTICE).
