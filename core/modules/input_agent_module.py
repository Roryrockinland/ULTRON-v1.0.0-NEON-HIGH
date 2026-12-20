"""
ULTRON INPUT AGENT MODULE — /mouse, /type, /key.

Hands ULTRON the real pointer and keyboard: move, click left/right, scroll,
type text, press shortcuts. Every action goes through desktop_control so there
is one place with the safety rules.

Deliberate limit: this module will type text and click where told, but it will
never type a password and will never click a button it was not told to click.
The point of an assistant is that it waits to be told what to do.
"""

from __future__ import annotations

import shlex
from typing import Any, Dict

from core.engine.module_loader import BaseCoreModule
import desktop_control as dc


class InputAgentModule(BaseCoreModule):
    name = "input_agent"
    description = "Move the pointer, click, scroll, type text and press key shortcuts."
    commands = ("/mouse", "/type", "/key")

    def health_check(self) -> Dict[str, Any]:
        return {
            "module": self.name,
            "status": "OK" if dc.IS_WINDOWS else "UNAVAILABLE",
            "detail": "pointer+keyboard ready" if dc.IS_WINDOWS else "Windows only",
        }

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        sub = (command or "").lstrip("/").lower()
        raw = args.strip()

        try:
            parts = shlex.split(raw) if raw else []
        except ValueError:
            parts = raw.split()

        if sub == "type":
            if not raw:
                return "[INPUT] Usage: /type <text to type into the focused window>"
            res = dc.type_text(raw)
            return (f"[INPUT] Typed {res.get('characters')} characters."
                    if res.get("ok") else f"[INPUT] {res.get('message')}")

        if sub == "key":
            if not raw:
                return "[INPUT] Usage: /key ctrl+s | /key alt+tab | /key enter"
            res = dc.press_keys(raw)
            return (f"[INPUT] Pressed {res.get('combo')}."
                    if res.get("ok") else f"[INPUT] {res.get('message')}")

        # /mouse ...
        if not parts or parts[0] in {"pos", "status"}:
            x, y = dc.cursor_position()
            w, h = dc.screen_size()
            return f"[MOUSE] Cursor at ({x}, {y}) on a {w}x{h} screen."

        action = parts[0].lower()
        if action in {"move", "to"} and len(parts) >= 3:
            try:
                res = dc.move_to(int(parts[1]), int(parts[2]))
            except ValueError:
                return "[MOUSE] Usage: /mouse move <x> <y>"
            return (f"[MOUSE] Moved to ({res.get('x')}, {res.get('y')})."
                    if res.get("ok") else f"[MOUSE] {res.get('message')}")

        if action in {"click", "klik"}:
            button = "right" if any(p.lower() in {"right", "kanan", "r"} for p in parts[1:]) else "left"
            coords = [p for p in parts[1:] if p.lstrip("-").isdigit()]
            x = int(coords[0]) if len(coords) >= 2 else None
            y = int(coords[1]) if len(coords) >= 2 else None
            double = any(p.lower() in {"double", "dua"} for p in parts[1:])
            res = dc.click(x, y, button=button, double=double)
            if not res.get("ok"):
                return f"[MOUSE] {res.get('message')}"
            return (f"[MOUSE] {button.title()} click at ({res.get('x')}, {res.get('y')})"
                    + (" (double)." if double else "."))
        if action in {"scroll", "gulir"}:
            amount = 120
            if len(parts) >= 2:
                try:
                    amount = int(parts[1])
                except ValueError:
                    pass
            res = dc.scroll(amount)
            return (f"[MOUSE] Scrolled {amount}." if res.get("ok") else f"[MOUSE] {res.get('message')}")

        return ("[MOUSE] Usage: /mouse pos | move <x> <y> | click [x y] [right] [double] "
                "| scroll <amount>")


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return InputAgentModule(context)
