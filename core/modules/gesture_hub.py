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

    # MediaPipe's GestureRecognizer emits these category names.
    GESTURE_ACTIONS: Dict[str, str] = {
        "Open_Palm": "dismiss_or_pause",
        "Closed_Fist": "minimize_active_window",
        "Pointing_Up": "focus_pointer",
        "Thumb_Down": "dismiss_or_pause",
        "Thumb_Up": "confirm_hud",
        "Victory": "take_screenshot",
        "ILoveYou": "dismiss_or_pause",
    }
    # Aliases so both the old internal names and the live ones work.
    GESTURE_ALIASES: Dict[str, str] = {
        "OPEN_PALM": "Open_Palm",
        "FIST": "Closed_Fist",
        "PINCH": "Pointing_Up",
        "PEACE": "Victory",
        "THUMBS_UP": "Thumb_Up",
        "THUMBS_DOWN": "Thumb_Down",
        "POINT": "Pointing_Up",
        "NONE": "None",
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

        # Live-camera state. `_lock` guards the fields the UI thread reads while
        # the capture thread writes them.
        self._lock = threading.Lock()
        self.camera_index: int = int(os.getenv("GESTURE_CAMERA_INDEX", "0") or 0)
        self.min_confidence: float = float(os.getenv("GESTURE_MIN_CONFIDENCE", "0.55") or 0.55)
        self.hold_seconds: float = float(os.getenv("GESTURE_HOLD_SEC", "0.45") or 0.45)
        self.last_error: str = ""
        self.hand_visible: bool = False
        self.last_seen_category: Optional[str] = None
        self._candidate: Optional[str] = None
        self._candidate_since: float = 0.0
        # The MediaPipe task bundle is fetched by tools/fetch_gesture_model.py.
        model = self.root_dir / "assets" / "models" / "gesture_recognizer.task"
        self.model_path = model

    @staticmethod
    def _can_import(pkg: str) -> bool:
        try:
            __import__(pkg)
            return True
        except Exception:
            return False

    def health_check(self) -> Dict[str, Any]:
        model_ok = self.model_path is not None and self.model_path.exists()
        return {
            "module": self.name,
            "status": "OK",
            "detail": (f"enabled={self.enabled}, cv2={self._has_cv2}, mediapipe={self._has_mp}, "
                       f"model={model_ok}, camera={self.camera_open}"),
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

        g = gesture_name.strip()
        canonical = self.GESTURE_ALIASES.get(g.upper(), g)
        action = self.GESTURE_ACTIONS.get(canonical)
        if not action:
            return f"[GestureHub] Unknown gesture '{g}'."

        self._last_gesture_ts = now
        self.history.append({"gesture": canonical, "action": action, "ts": now})

        mods = self.ctx.get("modules", {})
        if action == "take_screenshot":
            rec = mods.get("screen_recorder")
            return rec.take_screenshot("gesture") if rec else "[GestureHub] Victory -> take_screenshot"
        if action == "minimize_active_window":
            wm = mods.get("window_manager")
            return wm.handle("/win", "min") if wm else "[GestureHub] Closed_Fist -> minimize_active_window"

        emit = self.ctx.get("emit_hud_alert")
        if callable(emit):
            emit("GESTURE", f"{canonical} -> {action}")
        return f"[GestureHub] {canonical} -> {action}"

    def _camera_loop(self) -> None:
        """Open the webcam and classify gestures frame by frame.

        This used to grab frames and throw them away — the camera "opened" but
        nothing was ever detected, so gesture control could not work by
        construction. MediaPipe 1.5 also dropped the old `mp.solutions` API, so
        even a complete loop would have failed. The current implementation uses
        the Tasks `GestureRecognizer`, which is what ships today.
        """
        recognizer = None
        cap = None
        try:
            import cv2
            recognizer = self._build_recognizer()
            if recognizer is None:
                with self._lock:
                    self.last_error = "gesture model missing (assets/models/gesture_recognizer.task)"
                while not self._stop_event.is_set():
                    self._stop_event.wait(0.25)
                return

            # CAP_DSHOW avoids a multi-second MSMF hang on Windows.
            cap = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW)
            if not cap.isOpened():
                cap.release()
                cap = cv2.VideoCapture(self.camera_index)
            if not cap.isOpened():
                with self._lock:
                    self.camera_open = False
                    self.last_error = f"camera index {self.camera_index} could not be opened"
                return

            import mediapipe as mp
            with self._lock:
                self.camera_open = True
                self.last_error = ""

            while not self._stop_event.is_set():
                ok, frame = cap.read()
                if not ok:
                    self._stop_event.wait(0.08)
                    continue
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                result = recognizer.recognize(image)

                with self._lock:
                    self.hand_visible = bool(result.hand_landmarks)
                    self.last_seen_category = None

                if result.gestures:
                    for hand in result.gestures:
                        if not hand:
                            continue
                        top = hand[0]
                        name = (top.category_name or "").upper()
                        score = float(top.score or 0.0)
                        with self._lock:
                            self.last_seen_category = name
                        if score >= self.min_confidence:
                            self._on_detected(name, score)

                self._stop_event.wait(0.03)
        except Exception as exc:
            with self._lock:
                self.last_error = f"{type(exc).__name__}: {exc}"
        finally:
            if cap is not None:
                try:
                    cap.release()
                except Exception:
                    pass
            if recognizer is not None:
                try:
                    recognizer.close()
                except Exception:
                    pass
            with self._lock:
                self.camera_open = False

    def _build_recognizer(self):
        """Create a MediaPipe GestureRecognizer, or None if it can't be built."""
        path = self.model_path
        if path is None or not path.exists():
            return None
        try:
            import mediapipe as mp
            from mediapipe.tasks import python as mp_python
            from mediapipe.tasks.python import vision

            options = vision.GestureRecognizerOptions(
                base_options=mp_python.BaseOptions(model_asset_path=str(path)),
                num_hands=1,
                min_hand_detection_confidence=0.5,
                min_tracking_confidence=0.4,
            )
            return vision.GestureRecognizer.create_from_options(options)
        except Exception as exc:
            with self._lock:
                self.last_error = f"recognizer init failed: {type(exc).__name__}: {exc}"
            return None

    def _on_detected(self, name: str, score: float) -> None:
        """Debounce a detection and fire its action once it holds."""
        now = time.time()
        if name != self._candidate:
            self._candidate = name
            self._candidate_since = now
            return
        if now - self._candidate_since < self.hold_seconds:
            return
        if now - self._last_gesture_ts < self.gesture_cooldown_sec:
            return
        self._last_gesture_ts = now
        try:
            self.dispatch_gesture(name, bypass_cooldown=True)
        except Exception:
            pass
        emit = self.ctx.get("emit_hud_alert")
        if callable(emit):
            try:
                emit("GESTURE", f"{name} ({score:.2f})")
            except Exception:
                pass

    def start_camera(self) -> str:
        if self.camera_open:
            return "[GestureHub] Camera already running."
        if not self._has_cv2:
            return "[GestureHub] OpenCV is not installed; gesture control needs opencv-python."
        if not self._has_mp:
            return "[GestureHub] MediaPipe is not installed; gesture control needs mediapipe."
        if self.model_path is None or not self.model_path.exists():
            return "[GestureHub] Gesture model missing: assets/models/gesture_recognizer.task"
        self._stop_event.clear()
        self._candidate = None
        self._cam_thread = threading.Thread(target=self._camera_loop, daemon=True, name="ultron-gesture")
        self._cam_thread.start()
        # Give the thread a moment to actually open the device.
        for _ in range(40):
            if self.camera_open or self.last_error:
                break
            time.sleep(0.05)
        with self._lock:
            if self.camera_open:
                return f"[GestureHub] Camera {self.camera_index} open; watching for gestures."
            if self.last_error:
                return f"[GestureHub] Camera failed: {self.last_error}"
        return "[GestureHub] Camera starting..."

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
            model_ok = self.model_path is not None and self.model_path.exists()
            with self._lock:
                cam, err, hand, seen = self.camera_open, self.last_error, self.hand_visible, self.last_seen_category
            detail = f"camera_open={cam}, hand_visible={hand}, last_gesture={seen or 'none'}"
            if err:
                detail += f", error={err}"
            return (
                f"[GestureHub] enabled={self.enabled}, {detail}, cv2={self._has_cv2}, "
                f"mediapipe={self._has_mp}, model={model_ok}, camera_index={self.camera_index}, "
                f"events={len(self.history)}"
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
            if mode in {"on", "start", "open"}:
                return self.start_camera()
            if mode.isdigit():
                # /gesture camera 1 -> switch device
                self.stop_camera()
                self.camera_index = int(mode)
                return self.start_camera()
            return self.stop_camera()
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
