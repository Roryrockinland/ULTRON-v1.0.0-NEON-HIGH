"""
ULTRON SCREEN AGENT MODULE — /screen.

Exposes the screen-reading agent: /screen look (what code is visible),
/screen read (print the code it found), /screen report. The repair flow lives in
the router because it needs the provider callable; this module is the read side
so the capability is inspectable on its own.
"""

from __future__ import annotations

import shlex
from typing import Any, Dict

from core.engine.module_loader import BaseCoreModule
from core.engine import screen_agent


class ScreenAgentModule(BaseCoreModule):
    name = "screen_agent"
    description = "Capture the screen while minimised and read the code shown on it."
    commands = ("/screen",)

    def health_check(self) -> Dict[str, Any]:
        import desktop_control as dc
        backends = dc.ocr_backends()
        return {
            "module": self.name,
            "status": "OK",
            "detail": f"pillow={backends['pillow']}, ocr={backends['pytesseract'] or backends['winrt_ocr']}",
        }

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        try:
            parts = shlex.split(args) if args.strip() else ["look"]
        except ValueError:
            parts = args.split()
        sub = (parts[0] or "look").lower()

        if sub in {"look", "peek", "status"}:
            reading = screen_agent.read_screen_code()
            head = f"[SCREEN/{reading['source'].upper()}] {reading['summary']}"
            if reading.get("code"):
                lines = reading["code"].splitlines()[:20]
                body = "\n".join(f"  {ln}" for ln in lines)
                return f"{head}\n{body}"
            return head

        if sub == "read":
            reading = screen_agent.read_screen_code()
            if not reading.get("code"):
                return f"[SCREEN] {reading['summary']}"
            return f"[SCREEN] {reading.get('path') or reading.get('filename')}:\n{reading['code'][:3000]}"

        if sub == "capture":
            res = screen_agent.capture_now(save_dir=str(self.root_dir / "captures"))
            if not res.get("ok"):
                return f"[SCREEN] Capture failed: {res.get('message')}"
            path = res.get("path", "(not saved)")
            return f"[SCREEN] Captured {res['size'][0]}x{res['size'][1]} -> {path}"

        return "[SCREEN] Usage: /screen look | read | capture"


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return ScreenAgentModule(context)
