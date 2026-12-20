from __future__ import annotations

import shlex
import time
from typing import Any, Dict, List, Optional

from core.engine.module_loader import BaseCoreModule


class AlarmWatcherModule(BaseCoreModule):
    name = "alarm_watcher"
    description = "Timers, alarms, and reminders polled via non-blocking background ticks."
    commands = ("/alarm",)

    def __init__(self, context: Dict[str, Any]) -> None:
        super().__init__(context)
        self.alarms: List[Dict[str, Any]] = []
        self._next_id = 1

    def health_check(self) -> Dict[str, Any]:
        active = sum(1 for a in self.alarms if not a["fired"])
        return {"module": self.name, "status": "OK", "detail": f"active_alarms={active}"}

    def tick(self) -> Optional[Dict[str, Any]]:
        now = time.time()
        fired_labels: List[str] = []
        for alarm in self.alarms:
            if not alarm["fired"] and now >= alarm["fire_at"]:
                alarm["fired"] = True
                fired_labels.append(alarm["label"])
        if fired_labels:
            emit = self.ctx.get("emit_hud_alert")
            if callable(emit):
                emit("ALARM", ", ".join(fired_labels))
            return {"module": self.name, "event": "alarm_fired", "labels": fired_labels}
        return None

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        parts = shlex.split(args) if args.strip() else ["list"]
        sub = parts[0].lower()

        if sub in {"list", "status"}:
            pending = [a for a in self.alarms if not a["fired"]]
            if not pending:
                return "[AlarmWatcher] No active alarms."
            now = time.time()
            items = [f"#{a['id']} '{a['label']}' in {max(0, int(a['fire_at'] - now))}s" for a in pending]
            return "[AlarmWatcher] Active: " + " | ".join(items)

        if sub in {"set", "add", "timer"} and len(parts) >= 2:
            try:
                seconds = max(1, int(float(parts[1])))
            except ValueError:
                return "[AlarmWatcher] Usage: /alarm set <seconds> [label]"
            label = " ".join(parts[2:]) if len(parts) > 2 else "ULTRON Reminder"
            alarm = {"id": self._next_id, "label": label, "fire_at": time.time() + seconds, "fired": False}
            self._next_id += 1
            self.alarms.append(alarm)
            return f"[AlarmWatcher] Alarm #{alarm['id']} set for {seconds}s -> '{label}'."

        if sub == "clear":
            self.alarms.clear()
            return "[AlarmWatcher] All alarms cleared."

        return "[AlarmWatcher] Usage: /alarm list | set <seconds> [label] | clear"


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return AlarmWatcherModule(context)
