from __future__ import annotations

import shlex
from typing import Any, Dict

from core.engine.module_loader import BaseCoreModule


class GameAssistModule(BaseCoreModule):
    name = "game_assist"
    description = "Gaming performance mode toggle (low-overhead HUD & quick telemetry)."
    commands = ("/game",)

    def __init__(self, context: Dict[str, Any]) -> None:
        super().__init__(context)
        self.game_mode: bool = False
        self.profile: str = "balanced"

    def health_check(self) -> Dict[str, Any]:
        return {"module": self.name, "status": "OK", "detail": f"game_mode={self.game_mode}, profile={self.profile}"}

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        parts = shlex.split(args) if args.strip() else ["status"]
        sub = parts[0].lower()
        if sub == "status":
            tele = self.scanner.get_telemetry()
            return f"[GameAssist] game_mode={self.game_mode}, profile={self.profile}, CPU={tele['cpu_usage_percent']}%, RAM={tele['ram_usage_percent']}%"
        if sub in {"on", "boost"}:
            self.game_mode = True
            self.profile = "performance"
            return "[GameAssist] Performance Game Mode ON (low HUD overhead)."
        if sub in {"off", "normal"}:
            self.game_mode = False
            self.profile = "balanced"
            return "[GameAssist] Game Mode OFF (standard NEON HIGH profile)."
        return "[GameAssist] Usage: /game status | on | off"


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return GameAssistModule(context)
