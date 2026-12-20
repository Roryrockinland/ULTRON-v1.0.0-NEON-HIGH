from __future__ import annotations

import shlex
import time
from typing import Any, Dict, List
from urllib.parse import urlparse

from core.engine.module_loader import BaseCoreModule


class VisionWatchModule(BaseCoreModule):
    name = "vision_watch"
    description = "Laptop and phone/IP camera watch with strict URL scheme guard and captures/vision/ snapshots."
    commands = ("/vision",)

    def __init__(self, context: Dict[str, Any]) -> None:
        super().__init__(context)
        self.active: bool = False
        self.source: str = "laptop:0"
        self.snapshots: List[Dict[str, Any]] = []
        self._has_cv2 = self._can_import("cv2")
        self.snap_dir = self.root_dir / "captures" / "vision"
        self.snap_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _can_import(pkg: str) -> bool:
        try:
            __import__(pkg)
            return True
        except Exception:
            return False

    @staticmethod
    def _is_safe_source(src: str) -> bool:
        s = src.strip()
        if s.startswith("laptop:") or s.startswith("cam:"):
            return True
        parsed = urlparse(s)
        return parsed.scheme in {"http", "https", "rtsp"} and bool(parsed.netloc)

    def health_check(self) -> Dict[str, Any]:
        return {"module": self.name, "status": "OK", "detail": f"active={self.active}, source={self.source}, cv2={self._has_cv2}"}

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        parts = shlex.split(args) if args.strip() else ["status"]
        sub = parts[0].lower()

        if sub in {"status", "info"}:
            return f"[VisionWatch] active={self.active}, source={self.source}, cv2={self._has_cv2}, snapshots={len(self.snapshots)}"
        if sub in {"start", "on", "watch"}:
            if len(parts) >= 2:
                if not self._is_safe_source(parts[1]):
                    return "[VisionWatch] Rejected unsafe camera source (only laptop:, cam:, http/https/rtsp allowed)."
                self.source = parts[1]
            self.active = True
            return f"[VisionWatch] Watching source={self.source} (cv2={self._has_cv2})."
        if sub in {"stop", "off"}:
            self.active = False
            return "[VisionWatch] Stopped."
        if sub == "snap":
            label = parts[1] if len(parts) > 1 else "manual"
            out = self.snap_dir / f"vision_{label}_{int(time.time())}.txt"
            out.write_text(f"source={self.source} label={label} cv2={self._has_cv2}\n", encoding="utf-8")
            self.snapshots.append({"file": str(out), "label": label, "ts": time.time()})
            return f"[VisionWatch] Snapshot recorded -> captures/vision/{out.name}"
        return "[VisionWatch] Usage: /vision status | start [laptop:0|http://...] | stop | snap [label]"


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return VisionWatchModule(context)
