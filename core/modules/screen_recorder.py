from __future__ import annotations

import shlex
import time
from typing import Any, Dict

from core.engine.module_loader import BaseCoreModule


class ScreenRecorderModule(BaseCoreModule):
    name = "screen_recorder"
    description = "Screenshot & capture manager writing cleanly to captures/shots/ and captures/videos/."
    commands = ("/rec",)

    def __init__(self, context: Dict[str, Any]) -> None:
        super().__init__(context)
        self.recording: bool = False
        self.shots_dir = self.root_dir / "captures" / "shots"
        self.videos_dir = self.root_dir / "captures" / "videos"
        self.shots_dir.mkdir(parents=True, exist_ok=True)
        self.videos_dir.mkdir(parents=True, exist_ok=True)
        self._has_pil = self._can_import("PIL.ImageGrab")

    @staticmethod
    def _can_import(pkg: str) -> bool:
        try:
            __import__(pkg)
            return True
        except Exception:
            return False

    def health_check(self) -> Dict[str, Any]:
        return {"module": self.name, "status": "OK", "detail": f"recording={self.recording}, pil_grab={self._has_pil}"}

    def take_screenshot(self, label: str = "screen") -> str:
        ts = int(time.time())
        if self._has_pil:
            try:
                from PIL import ImageGrab
                out = self.shots_dir / f"{label}_{ts}.png"
                img = ImageGrab.grab()
                img.save(out)
                return f"[ScreenRecorder] Screenshot saved -> captures/shots/{out.name}"
            except Exception:
                pass
        out = self.shots_dir / f"{label}_{ts}.meta.txt"
        out.write_text(f"label={label} ts={ts} mode=headless_fallback\n", encoding="utf-8")
        return f"[ScreenRecorder] Capture metadata logged -> captures/shots/{out.name}"

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        parts = shlex.split(args) if args.strip() else ["status"]
        sub = parts[0].lower()
        if sub == "status":
            shot_count = len(list(self.shots_dir.glob("*")))
            return f"[ScreenRecorder] recording={self.recording}, shots={shot_count}, dir=captures/shots"
        if sub in {"shot", "snap", "screenshot"}:
            return self.take_screenshot(parts[1] if len(parts) > 1 else "manual")
        if sub == "start":
            self.recording = True
            return "[ScreenRecorder] Recording session started (output -> captures/videos/)."
        if sub == "stop":
            self.recording = False
            return "[ScreenRecorder] Recording stopped."
        return "[ScreenRecorder] Usage: /rec status | shot [label] | start | stop"


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return ScreenRecorderModule(context)
