"""Voice for Nova PC.

TTS uses Windows SAPI through PowerShell - zero extra downloads.
STT and wake word are optional extras so the base app stays light:

    pip install faster-whisper sounddevice
    pip install openwakeword          # optional "hey nova" wake word
"""
from __future__ import annotations

import base64
import queue
import subprocess
import threading
from typing import Callable

CREATE_NO_WINDOW = 0x08000000


def _powershell(script: str, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True,
        text=True,
        timeout=timeout,
        creationflags=CREATE_NO_WINDOW,
    )


def tts_available() -> bool:
    try:
        _powershell("Add-Type -AssemblyName System.Speech; 'ok'", timeout=15)
        return True
    except Exception:
        return False


def speak(text: str, rate: int = 0) -> str:
    """Speak text with the default Windows voice. Returns '' or an error."""
    text = (text or "").strip()
    if not text:
        return ""
    b64 = base64.b64encode(text.encode("utf-8")).decode("ascii")
    script = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f"$s.Rate = {max(-10, min(10, int(rate)))}; "
        f"$t = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{b64}')); "
        "$s.Speak($t); $s.Dispose()"
    )
    try:
        result = _powershell(script, timeout=max(30, len(text) // 8))
        return "" if result.returncode == 0 else (result.stderr or "TTS failed").strip()[:300]
    except Exception as exc:  # noqa: BLE001
        return str(exc)


def list_voices() -> list[str]:
    try:
        result = _powershell(
            "Add-Type -AssemblyName System.Speech; "
            "(New-Object System.Speech.Synthesis.SpeechSynthesizer).GetInstalledVoices() | "
            "ForEach-Object { $_.VoiceInfo.Name }",
            timeout=20,
        )
        return [line.strip() for line in (result.stdout or "").splitlines() if line.strip()]
    except Exception:
        return []


class Speaker:
    """Serialises speech so replies never talk over each other."""

    def __init__(self, rate: int = 0) -> None:
        self.rate = rate
        self._queue: queue.Queue[str | None] = queue.Queue()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self) -> None:
        while True:
            text = self._queue.get()
            if text is None:
                return
            speak(text, self.rate)

    def say(self, text: str) -> None:
        if text:
            self._queue.put(text)

    def stop(self) -> None:
        self._queue.put(None)


class Listener:
    """Optional microphone -> text using faster-whisper."""

    def __init__(self, model_size: str = "base.en") -> None:
        self.model_size = model_size
        self._model = None
        self._lock = threading.Lock()

    @staticmethod
    def available() -> bool:
        try:
            import faster_whisper  # noqa: F401
            import sounddevice  # noqa: F401

            return True
        except Exception:
            return False

    def _load(self):
        if self._model is None:
            from faster_whisper import WhisperModel

            self._model = WhisperModel(self.model_size, device="cpu", compute_type="int8")
        return self._model

    def record_and_transcribe(self, seconds: float = 5.0, sample_rate: int = 16000) -> tuple[str, str]:
        """Return (text, error). error is '' on success."""
        try:
            import sounddevice as sd
            import numpy as np
        except Exception:
            return "", (
                "Speech input needs: pip install faster-whisper sounddevice"
            )
        try:
            frames = int(seconds * sample_rate)
            audio = sd.rec(frames, samplerate=sample_rate, channels=1, dtype="float32")
            sd.wait()
            audio = np.squeeze(audio)
        except Exception as exc:  # noqa: BLE001
            return "", f"Microphone error: {exc}"

        try:
            with self._lock:
                model = self._load()
                segments, _info = model.transcribe(audio, language="en", beam_size=1)
                text = " ".join(seg.text.strip() for seg in segments).strip()
            return text, ""
        except Exception as exc:  # noqa: BLE001
            return "", f"Transcription error: {exc}"


class WakeWord:
    """Optional openWakeWord loop. Default model: hey_jarvis (free, offline)."""

    def __init__(self, on_wake: Callable[[], None], threshold: float = 0.6) -> None:
        self.on_wake = on_wake
        self.threshold = threshold
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @staticmethod
    def available() -> bool:
        try:
            import openwakeword  # noqa: F401
            import sounddevice  # noqa: F401

            return True
        except Exception:
            return False

    def start(self) -> str:
        if not self.available():
            return "Wake word needs: pip install openwakeword sounddevice"
        if self._thread and self._thread.is_alive():
            return "already listening"
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return "listening"

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        import numpy as np
        import sounddevice as sd
        from openwakeword.model import Model

        model = Model(inference_framework="onnx")
        frame_len = 1280  # 80 ms at 16 kHz
        last = 0.0
        with sd.InputStream(samplerate=16000, channels=1, dtype="int16") as stream:
            while not self._stop.is_set():
                frame, _overflow = stream.read(frame_len)
                scores = model.predict(np.squeeze(frame))
                score = max(scores.values()) if scores else 0.0
                if score >= self.threshold and last < self.threshold:
                    last = score
                    try:
                        self.on_wake()
                    except Exception:
                        pass
                else:
                    last = score
