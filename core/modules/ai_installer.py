from __future__ import annotations

import shlex
from typing import Any, Dict

from core.engine.module_loader import BaseCoreModule


class AIInstallerModule(BaseCoreModule):
    name = "ai_installer"
    description = "Hardware tier check, 3-layer AI readiness inspector, and Offline/NVIDIA NIM setup guide."
    commands = ("/ai",)

    def health_check(self) -> Dict[str, Any]:
        info = self.providers.get_active_provider_info()
        return {"module": self.name, "status": "OK", "detail": f"mode={info['active_mode']}, primary={info['primary_provider']}"}

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        parts = shlex.split(args) if args.strip() else ["status"]
        sub = parts[0].lower()
        info = self.providers.get_active_provider_info()

        if sub in {"hardware", "hw"}:
            prof = self.memory.get_system_profile() or self.scanner.run_first_install_discovery()
            return (
                f"[AIInstaller] OS={prof.get('os')} | CPU={prof.get('cpu_cores')} cores | "
                f"RAM={prof.get('ram_total_gb')} GB | Tier={prof.get('hardware_tier')} | "
                f"Models dir=assets/models/"
            )
        if sub == "status":
            return (
                f"[AIInstaller] Mode={info['active_mode']} | Primary={info['primary_provider']} | "
                f"Cloud={info['configured_providers'] or ['none']} | Last={info['last_used']}"
            )
        return "[AIInstaller] Usage: /ai status | hardware  (use /ai_mode, /ai_models, /ai_params to switch layers)"


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return AIInstallerModule(context)
