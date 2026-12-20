from __future__ import annotations

import shlex
from typing import Any, Dict, Optional

from core.engine.module_loader import BaseCoreModule


class AmbientWatchModule(BaseCoreModule):
    name = "ambient_watch"
    description = "Ambient CPU/RAM threshold watchdog with non-blocking alerts."
    commands = ("/ambient",)

    def __init__(self, context: Dict[str, Any]) -> None:
        super().__init__(context)
        self.enabled: bool = True
        self.cpu_threshold: float = 90.0
        self.ram_threshold: float = 90.0

    def health_check(self) -> Dict[str, Any]:
        return {"module": self.name, "status": "OK", "detail": f"enabled={self.enabled}, cpu<{self.cpu_threshold}%, ram<{self.ram_threshold}%"}

    def tick(self) -> Optional[Dict[str, Any]]:
        if not self.enabled:
            return None
        tele = self.scanner.get_telemetry()
        if tele.get("cpu_usage_percent", 0) >= self.cpu_threshold or tele.get("ram_usage_percent", 0) >= self.ram_threshold:
            return {"module": self.name, "event": "high_load", "cpu": tele["cpu_usage_percent"], "ram": tele["ram_usage_percent"]}
        return None

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        parts = shlex.split(args) if args.strip() else ["status"]
        sub = parts[0].lower()

        if sub == "status":
            tele = self.scanner.get_telemetry()
            return (
                f"[AmbientWatch] enabled={self.enabled} | CPU={tele['cpu_usage_percent']}% (limit {self.cpu_threshold}%) | "
                f"RAM={tele['ram_usage_percent']}% (limit {self.ram_threshold}%)"
            )
        if sub in {"on", "enable"}:
            self.enabled = True
            return "[AmbientWatch] Watchdog enabled."
        if sub in {"off", "disable"}:
            self.enabled = False
            return "[AmbientWatch] Watchdog paused."
        if sub == "limit" and len(parts) >= 3:
            try:
                self.cpu_threshold = max(30.0, min(99.0, float(parts[1])))
                self.ram_threshold = max(30.0, min(99.0, float(parts[2])))
                return f"[AmbientWatch] Thresholds updated -> CPU={self.cpu_threshold}%, RAM={self.ram_threshold}%."
            except ValueError:
                return "[AmbientWatch] Usage: /ambient limit <cpu_pct> <ram_pct>"
        return "[AmbientWatch] Usage: /ambient status | on | off | limit <cpu> <ram>"


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return AmbientWatchModule(context)
