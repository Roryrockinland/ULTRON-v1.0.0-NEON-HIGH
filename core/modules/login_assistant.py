from __future__ import annotations

import shlex
from typing import Any, Dict, List

from core.engine.module_loader import BaseCoreModule


class LoginAssistantModule(BaseCoreModule):
    name = "login_assistant"
    description = "Zero-plaintext session bookmark & 2FA login reminder helper."
    commands = ("/login",)

    def __init__(self, context: Dict[str, Any]) -> None:
        super().__init__(context)
        self.sessions: List[Dict[str, str]] = []

    def health_check(self) -> Dict[str, Any]:
        return {"module": self.name, "status": "OK", "detail": f"bookmarks={len(self.sessions)}, zero_plaintext=True"}

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        parts = shlex.split(args) if args.strip() else ["status"]
        sub = parts[0].lower()

        if sub in {"status", "list"}:
            names = [s["service"] for s in self.sessions]
            return f"[LoginAssistant] Zero-plaintext mode active | Bookmarks ({len(names)}): " + (", ".join(names) if names else "none")

        if sub == "add" and len(parts) >= 3:
            service, account = parts[1], self.guard.redact_secrets(parts[2])
            self.sessions.append({"service": service, "account_hint": account})
            return f"[LoginAssistant] Stored non-secret bookmark: {service} ({account}). Passwords are never saved."

        return "[LoginAssistant] Usage: /login status | list | add <service> <account_hint>"


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return LoginAssistantModule(context)
