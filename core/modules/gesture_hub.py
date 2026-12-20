from __future__ import annotations

import os
import shlex
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from core.engine.module_loader import BaseCoreModule


class EMASmoother:
    """Exponential Moving Average smoother for jitter-free hand landmarks."""

    def __init__(self, alpha: float = 0.35) -> None:
        self.alpha = max(0.05, min(0.95, alpha))
        self.state: Optional[Tuple[float, float]] = None

    def update(self, x: float, y: float) -> Tuple[float, float]:
        if self.state is None:
            self.state = (float(x), float(y))
        else:
            sx = self.alpha * float(x) + (1.0 - self.alpha) * self.state[0]
            sy = self.alpha * float(y) + (1.0 - self.alpha) * self.state[1]
            self.state = (sx, sy)
        return self.state

    def reset(self) -> None:
        self.state = None


class GestureHubModule(BaseCoreModule):
    name = "gesture_hub"
    description = "Hand-gesture control hub with OpenCV/MediaPipe support, EMA smoothing, cooldown, and module routing."
    commands = ("/gesture",)

    GESTURE_ACTIONS: Dict[str, str] = {
        "OPEN_PALM": "dismiss_or_pause",
        "FIST": "minimize_active_window",
        "PINCH": "trigger_ocr",
        "PEACE": "take_screenshot",
        "THUMBS_UP": "confirm_hud",
    }

    def __init__(self, context: Dict[str, Any]) -> None:
        super().__init__(context)
        self.enabled: bool = True
        self.camera_open: bool = False
        alpha = float(os.getenv("GESTURE_EMA_ALPHA", "0.35") or 0.35)
        self.smoother = EMASmoother(alpha=alpha)
        self._has_cv2 = self._can_import("cv2")
        self._has_mp = self._can_import("mediapipe")
        self._stop_event = threading.Event()
        self._cam_thread: Optional[threading.Thread] = None
        self._last_gesture_ts: float = 0.0
        self.gesture_cooldown_sec: float = float(os.getenv("GESTURE_COOLDOWN_SEC", "1.5") or 1.5)
        self.history: List[Dict[str, Any]] = []

    @staticmethod
    def _can_import(pkg: str) -> bool:
        try:
            __import__(pkg)
            return True
        except Exception:
            return False

    def health_check(self) -> Dict[str, Any]:
        return {
            "module": self.name,
            "status": "OK",
            "detail": f"enabled={self.enabled}, cv2={self._has_cv2}, mediapipe={self._has_mp}, alpha={self.smoother.alpha}",
        }

    def smooth_point(self, x: float, y: float) -> Tuple[float, float]:
        return self.smoother.update(x, y)

    @staticmethod
    def classify_fingers(extended_count: int, pinch_dist: float = 1.0) -> Optional[str]:
        if pinch_dist < 0.05:
            return "PINCH"
        if extended_count == 0:
            return "FIST"
        if extended_count == 1:
            return "THUMBS_UP"
        if extended_count == 2:
            return "PEACE"
        if extended_count >= 4:
            return "OPEN_PALM"
        return None

    def dispatch_gesture(self, gesture_name: str, bypass_cooldown: bool = False) -> str:
        if not self.enabled:
            return "[GestureHub] Gesture control is disabled."
        now = time.time()
        if not bypass_cooldown and (now - self._last_gesture_ts) < self.gesture_cooldown_sec:
            return "[GestureHub] Cooldown active."

        g = gesture_name.strip().upper()
        action = self.GESTURE_ACTIONS.get(g)
        if not action:
            return f"[GestureHub] Unknown gesture '{g}'."

        self._last_gesture_ts = now
        self.history.append({"gesture": g, "action": action, "ts": now})

        mods = self.ctx.get("modules", {})
        if action == "take_screenshot":
            rec = mods.get("screen_recorder")
            return rec.take_screenshot("gesture") if rec else "[GestureHub] PEACE -> take_screenshot"
        if action == "trigger_ocr":
            ocr = mods.get("ocr_reader")
            return ocr.handle("/ocr", "status") if ocr else "[GestureHub] PINCH -> trigger_ocr"
        if action == "minimize_active_window":
            wm = mods.get("window_manager")
            return wm.handle("/win", "min") if wm else "[GestureHub] FIST -> minimize_active_window"

        emit = self.ctx.get("emit_hud_alert")
        if callable(emit):
            emit("GESTURE", f"{g} -> {action}")
        return f"[GestureHub] {g} -> {action}"

    def _camera_loop(self) -> None:
        if not self._has_cv2:
            while not self._stop_event.is_set():
                self._stop_event.wait(0.25)
            return
        try:
            import cv2
            cap = cv2.VideoCapture(0)
            while not self._stop_event.is_set() and cap.isOpened():
                ok, _frame = cap.read()
                if not ok:
                    self._stop_event.wait(0.1)
                    continue
                self._stop_event.wait(0.05)
            cap.release()
        except Exception:
            pass
        finally:
            self.camera_open = False

    def start_camera(self) -> str:
        if self.camera_open:
            return "[GestureHub] Camera already running."
        if not self._has_cv2:
            return "[GestureHub] OpenCV not installed; running in headless simulation mode."
        self._stop_event.clear()
        self.camera_open = True
        self._cam_thread = threading.Thread(target=self._camera_loop, daemon=True)
        self._cam_thread.start()
        return "[GestureHub] Camera started."

    def stop_camera(self) -> str:
        self._stop_event.set()
        self.camera_open = False
        return "[GestureHub] Camera stopped."

    def shutdown(self) -> None:
        self.stop_camera()

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        parts = shlex.split(args) if args.strip() else ["status"]
        sub = parts[0].lower()

        if sub in {"status", "info"}:
            return (
                f"[GestureHub] enabled={self.enabled}, camera_open={self.camera_open}, "
                f"cv2={self._has_cv2}, mediapipe={self._has_mp}, alpha={self.smoother.alpha}, events={len(self.history)}"
            )
        if sub in {"on", "enable"}:
            self.enabled = True
            return "[GestureHub] Enabled."
        if sub in {"off", "disable"}:
            self.enabled = False
            self.stop_camera()
            return "[GestureHub] Disabled."
        if sub == "camera":
            mode = parts[1].lower() if len(parts) > 1 else ("off" if self.camera_open else "on")
            return self.start_camera() if mode in {"on", "start", "open"} else self.stop_camera()
        if sub == "smooth" and len(parts) >= 3:
            try:
                sx, sy = self.smooth_point(float(parts[1]), float(parts[2]))
                return f"[GestureHub] EMA -> ({sx:.4f}, {sy:.4f})"
            except ValueError:
                return "[GestureHub] Usage: /gesture smooth <x> <y>"
        if sub == "classify":
            try:
                fingers = int(parts[1]) if len(parts) > 1 else 0
                pinch = float(parts[2]) if len(parts) > 2 else 1.0
                return f"[GestureHub] Classified -> {self.classify_fingers(fingers, pinch) or 'UNKNOWN'}"
            except ValueError:
                return "[GestureHub] Usage: /gesture classify <fingers> [pinch_dist]"
        if sub in {"trigger", "sim", "dispatch"} and len(parts) >= 2:
            return self.dispatch_gesture(parts[1], bypass_cooldown=("--force" in parts[2:]))

        return "[GestureHub] Usage: /gesture status | on | off | camera <on|off> | smooth <x> <y> | classify <n> [pinch] | trigger <GESTURE> [--force]"


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return GestureHubModule(context)
