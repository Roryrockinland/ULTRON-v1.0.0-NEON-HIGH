from __future__ import annotations

import shlex
import time
from typing import Any, Dict, List

from core.engine.module_loader import BaseCoreModule


class ClapWakeModule(BaseCoreModule):
    name = "clap_wake"
    description = "Double-clap acoustic wake trigger wired to Voice-to-Voice activation."
    commands = ("/clap",)

    def __init__(self, context: Dict[str, Any]) -> None:
        super().__init__(context)
        self.enabled: bool = True
        self.threshold: float = 0.65
        self.window_sec: float = 0.85
        self._clap_timestamps: List[float] = []
        self.wake_count: int = 0

    def health_check(self) -> Dict[str, Any]:
        return {"module": self.name, "status": "OK", "detail": f"enabled={self.enabled}, wakes={self.wake_count}"}

    def register_clap(self, peak: float = 0.9) -> str:
        if not self.enabled or peak < self.threshold:
            return "[ClapWake] Ignored (below threshold or disabled)."
        now = time.time()
        self._clap_timestamps = [t for t in self._clap_timestamps if now - t <= self.window_sec]
        self._clap_timestamps.append(now)
        if len(self._clap_timestamps) >= 2:
            self._clap_timestamps.clear()
            self.wake_count += 1
            emit = self.ctx.get("emit_hud_alert")
            if callable(emit):
                emit("CLAP_WAKE", "Double-clap detected -> Voice listening ready")
            return f"[ClapWake] Double-clap detected! ULTRON awakened (#{self.wake_count})."
        return "[ClapWake] First clap registered; waiting for second clap."

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        parts = shlex.split(args) if args.strip() else ["status"]
        sub = parts[0].lower()
        if sub == "status":
            return f"[ClapWake] enabled={self.enabled}, threshold={self.threshold}, wakes={self.wake_count}"
        if sub in {"on", "enable"}:
            self.enabled = True
            return "[ClapWake] Enabled."
        if sub in {"off", "disable"}:
            self.enabled = False
            return "[ClapWake] Disabled."
        if sub in {"sim", "test"}:
            self.register_clap(0.95)
            return self.register_clap(0.95)
        return "[ClapWake] Usage: /clap status | on | off | sim"


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return ClapWakeModule(context)
