from __future__ import annotations

import json
from typing import Any, Dict, List

from core.engine.module_loader import BaseCoreModule


class FormAssistantModule(BaseCoreModule):
    name = "form_assistant"
    description = "Structured form field mapper and safe autofill template generator."
    commands = ("/form",)

    def health_check(self) -> Dict[str, Any]:
        return {"module": self.name, "status": "OK", "detail": "mapper_ready"}

    @staticmethod
    def _classify_field(name: str) -> str:
        low = name.lower()
        if any(k in low for k in ("pass", "sandi", "pin", "otp", "secret")):
            return "SENSITIVE_MANUAL_ONLY"
        if "email" in low or "mail" in low:
            return "email"
        if any(k in low for k in ("phone", "telp", "hp", "wa", "whatsapp")):
            return "phone"
        if any(k in low for k in ("nama", "name")):
            return "full_name"
        if any(k in low for k in ("alamat", "address")):
            return "address"
        return "text"

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        raw = (args or "").strip()
        if not raw or raw.lower() == "status":
            return "[FormAssistant] Ready. Usage: /form map Field 1, Field 2, Field 3"
        if raw.lower().startswith("map "):
            fields_raw = raw[4:].strip()
        else:
            fields_raw = raw
        fields: List[str] = [f.strip() for f in fields_raw.split(",") if f.strip()]
        mapped = {f: self._classify_field(f) for f in fields}
        return f"[FormAssistant] Mapped {len(mapped)} fields -> {json.dumps(mapped, ensure_ascii=False)}"


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return FormAssistantModule(context)
