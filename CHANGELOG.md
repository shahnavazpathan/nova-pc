# Changelog

All notable changes to Nova PC.

## [0.2.0] - 2026-12-18

Multi-chat UI, app launcher, system stats, local model recommendations and
one-key online presets.

### Added

- Four-tab UI: **Chat**, **Apps**, **Models** and **Settings**.
- Multi-chat history: the top-left **+** starts a new chat and opens the chat
  list; switch or delete chats, and delete all chats from Settings.
- **Apps** tab: discovers installed apps with `Get-StartApps` (including
  Metrolist and OpenCode), search, launch, and quick actions for volume, media,
  screenshot, timer and lock.
- **Models** tab: live free RAM, free storage and CPU cards; a 14-model local
  catalog scored for this PC (80% total-RAM fit, free-RAM headroom, free disk);
  one-click install and use through Ollama; an Ollama-not-running hint.
- Online mode presets: OpenCode Zen (`deepseek-v4.1-flash-free`), FreeLLMAPI
  local router (`127.0.0.1:3001/v1`, also probes port `31415`), Groq,
  OpenRouter, OpenAI and custom endpoints, with a Test connection button.
- Notes editor and quick web search in the UI.
- Origin check for POST requests to the local server.

### Changed

- Default local model is now `qwen2.5:1.5b`. Existing configs keep their model
  and custom online endpoint (`online.preset` migrates to `custom`).
- Chat storage upgraded to multi-chat conversations with active-chat tracking.
- `open_app` / `close_app` resolve installed apps instead of a hard-coded list.
- Model recommendations follow the pocket-ai fit rules.

## [0.1.1] - 2026-12-04

Windows packaging release.

### Added

- Portable `NovaPC.exe` (single file, no Python required).
- `NovaPC-Setup-0.1.1.exe` per-user installer with Start-menu shortcut,
  optional desktop shortcut and uninstaller.
- App icon and Windows file-version metadata.
- Frozen-app asset loading and a crash log at `%APPDATA%\NovaPC\crash.log`.
- SHA-256 checksums for every release asset.

### Changed

- Release workflow now runs on Windows and publishes the exe, installer and
  source zip together.
- README documents downloads, SmartScreen, versioning and local builds.

## [0.1.0] - 2026-12-04

First public build.

### Added

- Pocket-ai style dark chat UI with editable assistant name.
- Local HTTP server and Edge app window (browser fallback).
- Fast regex commands: open/close apps, web search, play media, clipboard,
  screenshot/OCR, volume/media keys, timers, notes, system info, lock PC.
- Confirmation flow for closing apps and locking Windows.
- Spoken replies with the built-in Windows SAPI voice.
- Local LLM support through Ollama, plus an optional OpenAI-compatible fallback.
- SQLite chat history, notes and facts in `%APPDATA%\NovaPC`.
- Optional `faster-whisper` speech input and `openWakeWord` "Hey Nova" wake word.
- Settings, notes, model refresh and a Quit button in the UI.
- CLI mode: `python -m nova --cli`.
- Tag-based GitHub Releases workflow.
