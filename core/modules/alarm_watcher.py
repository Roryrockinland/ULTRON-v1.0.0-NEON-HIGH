from __future__ import annotations

import re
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

    @staticmethod
    def _parse_duration(raw: str) -> Optional[float]:
        """Turn '15m', '2h', '90s', '1h30m', '10:00' or '900' into seconds."""
        raw = (raw or "").strip().lower()
        if not raw:
            return None
        try:
            return float(raw)  # bare number = seconds
        except ValueError:
            pass
        clock = re.fullmatch(r"(\d{1,3}):(\d{2})(?::(\d{2}))?", raw)
        if clock:
            a, b, c = clock.groups()
            return int(a) * 3600 + int(b) * 60 + (int(c) if c else 0)
        units = {"h": 3600, "hr": 3600, "hour": 3600, "hours": 3600,
                 "m": 60, "min": 60, "mins": 60, "minute": 60, "minutes": 60,
                 "s": 1, "sec": 1, "secs": 1, "second": 1, "seconds": 1}
        total = 0.0
        found = False
        for value, unit in re.findall(r"(\d+(?:\.\d+)?)\s*([a-z]+)", raw):
            if unit in units:
                total += float(value) * units[unit]
                found = True
        return total if found else None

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
            raw = parts[1].strip().lower()
            # Accept human durations, not just bare seconds: "15m", "2h",
            # "90s", "1h30m", "10:00" or plain "900". Only seconds used to work,
            # so "remind me in 15 minutes" produced an error message instead of
            # a reminder.
            seconds = self._parse_duration(raw)
            if seconds is None and len(parts) >= 3:
                # "set 15 minutes" may arrive as two tokens.
                seconds = self._parse_duration(f"{parts[1]}{parts[2]}")
                if seconds is not None:
                    parts = [parts[0]] + parts[2:]
            if seconds is None:
                return "[AlarmWatcher] Usage: /alarm set <duration> [label]  (e.g. 15m, 2h, 90s, 1h30m)"
            seconds = max(1, int(seconds))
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
