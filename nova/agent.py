"""Nova's brain: fast regex commands first, local LLM second, tools last.

The fast path exists so common commands ("open chrome", "volume up") work
instantly even while a 3B model is still loading on a slow CPU.
"""
from __future__ import annotations

import json
import re
import time
from typing import Any, Callable

from .config import Config
from .llm import LLM, LLMError
from .memory import Memory
from .tools import TOOL_SPECS, Tools

# Tools that change something the user may not want changed.
CONFIRM_TOOLS = {"close_app", "lock_pc"}

GREETINGS = {
    "hi",
    "hello",
    "hey",
    "hey nova",
    "hi nova",
    "hello nova",
    "good morning",
    "good evening",
    "good night",
    "thanks",
    "thank you",
}


class Agent:
    def __init__(
        self,
        config: Config,
        memory: Memory,
        tools: Tools,
        llm: LLM,
        on_event: Callable[[dict], None] | None = None,
    ) -> None:
        self.config = config
        self.memory = memory
        self.tools = tools
        self.llm = llm
        self.on_event = on_event or (lambda _event: None)
        self.pending: dict[str, Any] | None = None
        self.last_provider = ""

    # ---- helpers ----------------------------------------------------------
    def _emit(self, kind: str, **data: Any) -> None:
        try:
            self.on_event({"type": kind, **data})
        except Exception:
            pass

    def _result(self, reply: str, provider: str, **extra: Any) -> dict[str, Any]:
        out = {
            "reply": reply,
            "provider": provider,
            "pending": bool(self.pending),
            "time": time.time(),
        }
        out.update(extra)
        self.last_provider = provider
        if provider != "error":
            self.memory.add_message("assistant", reply, {"provider": provider})
        self._emit("assistant", text=reply, provider=provider, **extra)
        return out

    def _ask_confirm(self, tool: str, args: dict, text: str) -> dict[str, Any]:
        self.pending = {"tool": tool, "args": args}
        return self._result(text, "router", pending_tool=tool)

    @staticmethod
    def _clean(text: str) -> str:
        text = text.strip().strip(" .!?,")
        text = re.sub(r"\s+please$", "", text, flags=re.I)
        return text.strip(" .!?,")

    # ---- fast router ------------------------------------------------------
    def _route(self, text: str) -> dict[str, Any] | None:
        t = text.strip()
        low = t.lower().rstrip(" .!?")

        if low in GREETINGS:
            if low in ("thanks", "thank you"):
                return self._result("You're welcome.", "router")
            return self._result(f"Hey, I'm {self.config.name}. What can I do?", "router")

        if re.fullmatch(r"(?:what(?:'s| is)?(?: the)? )?time(?: is it)?", low):
            return self._result(time.strftime("It's %I:%M %p."), "router")
        if re.fullmatch(
            r"(?:what(?:'s| is)?(?: the)? )?date(?: is it| today)?|today'?s date", low
        ):
            return self._result(time.strftime("Today is %A, %d %B %Y."), "router")

        # volume / media
        if re.search(r"\b(volume|sound)\b", low) and re.search(r"\b(up|raise|increase|louder)\b", low):
            return self._result(self.tools.volume("up"), "router")
        if re.search(r"\b(volume|sound)\b", low) and re.search(r"\b(down|lower|decrease|quieter)\b", low):
            return self._result(self.tools.volume("down"), "router")
        if re.fullmatch(r"(mute|unmute|toggle mute)( the (volume|sound))?", low):
            return self._result(self.tools.volume("mute"), "router")
        if re.fullmatch(r"(pause|resume|stop)( (the )?(music|song|video|media))?", low):
            return self._result(self.tools.media("pause"), "router")
        if re.fullmatch(r"(next|skip)( (the )?(song|track|video))?", low):
            return self._result(self.tools.media("next"), "router")
        if re.fullmatch(r"(previous|prev|go back)( (the )?(song|track))?", low):
            return self._result(self.tools.media("previous"), "router")

        # notes
        if re.fullmatch(r"(show |list |read )?(my )?notes", low):
            return self._result(self.tools.list_notes(), "router")
        m = re.match(r"^(?:add a note|make a note|note|remember|save a note)(?: that| to|:)?\s+(.+)$", t, re.I)
        if m:
            return self._result(self.tools.add_note(m.group(1)), "router")

        # clipboard / screen
        if re.search(r"\b(clipboard|what did i copy|what'?s copied)\b", low):
            return self._result(self.tools.read_clipboard(), "router")
        if re.search(r"\b(screenshot|screen shot|capture the screen)\b", low):
            return self._result(self.tools.screenshot(), "router")
        if re.search(r"\b(read|what'?s on|what is on) (the |my )?screen\b", low):
            return self._result(self.tools.screen_text(), "router")

        # system
        if re.search(r"\b(system info|system status|how much (ram|memory)|disk space|free space|cpu usage)\b", low):
            return self._result(self.tools.system_info(), "router")

        # lock (confirm)
        if re.fullmatch(r"(lock|lock the pc|lock my pc|lock windows|lock computer)", low):
            if self.config.get("safe_mode", True):
                return self._ask_confirm("lock_pc", {}, "Lock the PC? Say yes to confirm.")
            return self._result(self.tools.run("lock_pc"), "router")

        # timers: "set a timer for 5 minutes", "timer 10 min", "remind me in 30 minutes to drink water"
        m = re.search(
            r"(?:timer|remind me)\s*(?:for|in)?\s*(\d+(?:\.\d+)?)\s*(seconds?|secs?|minutes?|mins?|hours?|hrs?)"
            r"(?:\s+(?:to|about|for)\s+(.+))?",
            low,
        )
        if m:
            amount = float(m.group(1))
            unit = m.group(2)
            label = (m.group(3) or "Timer").strip().capitalize()
            if unit.startswith("hour") or unit.startswith("hr"):
                amount *= 60
            elif unit.startswith("sec"):
                amount /= 60
            return self._result(self.tools.set_timer(amount, label), "router")

        # play media (before search/open)
        m = re.match(r"^(?:play|put on)\s+(.+?)(?:\s+(?:on|in)\s+(youtube music|ytmusic|youtube|spotify))?$", t, re.I)
        if m and m.group(1).strip().lower() not in ("music", "something"):
            service = (m.group(2) or "").lower() or None
            return self._result(self.tools.play_media(self._clean(m.group(1)), service), "router")

        # web search
        m = re.match(r"^(?:search|google|look up|find)(?:\s+(?:for|about))?\s+(.+)$", t, re.I)
        if m:
            return self._result(self.tools.web_search(m.group(1).strip()), "router")

        # open a path / folder
        m = re.match(r"^(?:open|show)\s+(?:the\s+)?(?:folder|file|path)\s+(.+)$", t, re.I)
        if m:
            return self._result(self.tools.open_path(m.group(1).strip()), "router")

        # open app (keep last so "open youtube and search..." still works)
        m = re.match(r"^(?:open|launch|start|run)\s+(.+)$", t, re.I)
        if m:
            target = self._clean(m.group(1))
            # "open youtube and search for X" -> let the LLM split it
            if re.search(r"\b(and|then)\b", target, re.I):
                return None
            return self._result(self.tools.open_app(target), "router")

        # close app (confirm)
        m = re.match(r"^(?:close|quit|kill|stop)\s+(.+)$", t, re.I)
        if m and not re.search(r"\b(music|song|video|media|timer)\b", m.group(1), re.I):
            target = self._clean(m.group(1))
            if self.config.get("safe_mode", True):
                return self._ask_confirm(
                    "close_app", {"name": target}, f"Close {target}? Say yes to confirm."
                )
            return self._result(self.tools.run("close_app", {"name": target}), "router")

        return None

    # ---- LLM path ---------------------------------------------------------
    def _system_prompt(self) -> str:
        return (
            self.config.system_prompt()
            + "\n\nYou control a Windows PC. Reply with ONE JSON object and nothing else.\n"
            'To run a tool: {"tool": "<name>", "args": {...}}\n'
            'To answer normally: {"reply": "your short answer"}\n'
            "Use a tool only when the user asks for an action. Never claim an action "
            "you did not take. If a request is ambiguous, ask a short question.\n\n"
            + TOOL_SPECS
        )

    def _parse_json(self, raw: str) -> dict | None:
        raw = raw.strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.S)
        try:
            data = json.loads(raw)
            return data if isinstance(data, dict) else None
        except Exception:
            pass
        m = re.search(r"\{.*\}", raw, re.S)
        if m:
            try:
                data = json.loads(m.group(0))
                return data if isinstance(data, dict) else None
            except Exception:
                return None
        return None

    def _ask_llm(self, text: str) -> dict[str, Any]:
        history = self.memory.history(int(self.config.get("history_limit", 40)))
        messages: list[dict[str, str]] = [{"role": "system", "content": self._system_prompt()}]
        for item in history[-20:]:
            if item["role"] in ("user", "assistant"):
                messages.append({"role": item["role"], "content": item["content"][:1200]})

        self._emit("thinking", text="Thinking…")
        try:
            raw, provider = self.llm.chat(messages)
        except LLMError as exc:
            self._emit("error", text=str(exc))
            model = str(self.config.get("model", "qwen2.5:1.5b"))
            return self._result(
                "I can't reach a model right now.\n\n"
                f"Local: install Ollama, then open Models and install {model}.\n"
                "Online: open Models, pick a provider and paste your key.\n\n"
                f"Details: {exc}",
                "error",
            )

        data = self._parse_json(raw)
        if not data:
            return self._result(raw, provider)

        if "tool" in data and isinstance(data["tool"], str):
            name = data["tool"]
            args = data.get("args") if isinstance(data.get("args"), dict) else {}
            if name in CONFIRM_TOOLS and self.config.get("safe_mode", True):
                what = args.get("name", "that")
                if name == "close_app":
                    question = f"Close {what}? Say yes to confirm."
                elif name == "lock_pc":
                    question = "Lock the PC? Say yes to confirm."
                else:
                    question = f"{name.replace('_', ' ').title()}? Say yes to confirm."
                return self._ask_confirm(name, args, question)
            self._emit("tool", text=name, args=args)
            result = self.tools.run(name, args)
            return self._result(result, provider, tool=name)

        if "reply" in data:
            return self._result(str(data["reply"]).strip(), provider)

        return self._result(raw, provider)

    # ---- public -----------------------------------------------------------
    def handle(self, text: str, chat_id: str | None = None) -> dict[str, Any]:
        text = (text or "").strip()
        if not text:
            return {"reply": "Say something and I'll help.", "provider": "router", "pending": False}
        self.memory.ensure_chat(chat_id)

        # pending confirmation takes priority
        if self.pending:
            low = text.lower().strip(" .!?")
            if low in ("yes", "y", "yeah", "yep", "ok", "okay", "do it", "confirm", "sure"):
                return self.confirm(True)
            if low in ("no", "n", "nope", "cancel", "stop", "don't", "dont"):
                return self.confirm(False)
            # a different request cancels the pending action
            self.pending = None

        self.memory.add_message("user", text)
        self._emit("user", text=text)

        routed = self._route(text)
        if routed is not None:
            return routed
        return self._ask_llm(text)

    def confirm(self, ok: bool, chat_id: str | None = None) -> dict[str, Any]:
        self.memory.ensure_chat(chat_id)
        pending, self.pending = self.pending, None
        if not pending:
            return self._result("There is nothing waiting for confirmation.", "router")
        if not ok:
            return self._result("Cancelled.", "router")
        result = self.tools.run(pending["tool"], pending.get("args") or {})
        return self._result(result, "router", tool=pending["tool"])

    def status(self) -> dict[str, Any]:
        info = self.llm.status()
        return {
            **info,
            "name": self.config.name,
            "provider_setting": self.config.get("provider"),
            "safe_mode": bool(self.config.get("safe_mode", True)),
            "voice": {
                "tts": bool(self.config.get("voice.tts", True)),
                "stt_model": self.config.get("voice.stt_model"),
            },
        }
