# Changelog

All notable changes to Nova PC.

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
