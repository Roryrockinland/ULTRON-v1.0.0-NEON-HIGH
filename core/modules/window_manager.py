from __future__ import annotations

import platform
import shlex
from typing import Any, Dict, List

from core.engine.module_loader import BaseCoreModule


class WindowManagerModule(BaseCoreModule):
    name = "window_manager"
    description = "Active desktop window inspection, minimize/focus actions with headless fallback."
    commands = ("/win",)

    def __init__(self, context: Dict[str, Any]) -> None:
        super().__init__(context)
        self.last_action: str = "idle"
        self._has_gw = self._can_import("pygetwindow")

    @staticmethod
    def _can_import(pkg: str) -> bool:
        try:
            __import__(pkg)
            return True
        except Exception:
            return False

    def health_check(self) -> Dict[str, Any]:
        return {"module": self.name, "status": "OK", "detail": f"os={platform.system()}, pygetwindow={self._has_gw}"}

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        parts = shlex.split(args) if args.strip() else ["active"]
        sub = parts[0].lower()

        if sub in {"active", "status"}:
            title = "Headless/Terminal Session"
            if self._has_gw:
                try:
                    import pygetwindow as gw
                    aw = gw.getActiveWindow()
                    if aw and getattr(aw, "title", None):
                        title = aw.title
                except Exception:
                    pass
            return f"[WindowManager] Active window: {title} (last_action={self.last_action})"

        if sub == "list":
            titles: List[str] = []
            if self._has_gw:
                try:
                    import pygetwindow as gw
                    titles = [t for t in gw.getAllTitles() if t.strip()][:12]
                except Exception:
                    titles = []
            return f"[WindowManager] Windows ({len(titles)}): " + (", ".join(titles) if titles else "none/headless")

        if sub in {"min", "minimize"}:
            self.last_action = "minimize"
            if self._has_gw:
                try:
                    import pygetwindow as gw
                    aw = gw.getActiveWindow()
                    if aw:
                        aw.minimize()
                        return f"[WindowManager] Minimized '{aw.title}'."
                except Exception as exc:
                    return f"[WindowManager] Minimize fallback notice: {exc}"
            return "[WindowManager] Minimize queued (headless/no-pygetwindow fallback)."

        if sub in {"max", "maximize"}:
            self.last_action = "maximize"
            if self._has_gw:
                try:
                    import pygetwindow as gw
                    aw = gw.getActiveWindow()
                    if aw:
                        aw.maximize()
                        return f"[WindowManager] Maximized '{aw.title}'."
                except Exception as exc:
                    return f"[WindowManager] Maximize fallback notice: {exc}"
            return "[WindowManager] Maximize queued (headless/no-pygetwindow fallback)."

        return "[WindowManager] Usage: /win active | list | min | max"


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return WindowManagerModule(context)
