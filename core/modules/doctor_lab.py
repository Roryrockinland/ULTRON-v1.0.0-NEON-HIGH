from __future__ import annotations

import json
import shutil
import sys
import time
from typing import Any, Dict, List

from core.engine.module_loader import BaseCoreModule, CORE_MODULE_REGISTRY


class DoctorLabModule(BaseCoreModule):
    name = "doctor_lab"
    description = "Full architecture diagnostics, directory health check, auto-repair, and reports/doctor_report.json audit."
    commands = ("/doctor",)

    REQUIRED_DIRS = (
        "core/engine",
        "core/modules",
        "desktop_ui",
        "plugins",
        "agents",
        "assets/models",
        "config",
        "reports",
        "backups",
        "captures/shots",
        "captures/videos",
        "captures/vision",
        "workspace/writing",
    )

    def health_check(self) -> Dict[str, Any]:
        missing = [d for d in self.REQUIRED_DIRS if not (self.root_dir / d).exists()]
        return {"module": self.name, "status": "OK", "detail": f"missing_dirs={len(missing)}, python={sys.version.split()[0]}"}

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        sub = (args or "check").strip().lower()
        if sub in {"fix", "repair"}:
            for d in self.REQUIRED_DIRS:
                (self.root_dir / d).mkdir(parents=True, exist_ok=True)

        missing: List[str] = [d for d in self.REQUIRED_DIRS if not (self.root_dir / d).exists()]
        mods = self.ctx.get("modules", {})
        report = {
            "ts": int(time.time()),
            "python": sys.version.split()[0],
            "missing_dirs": missing,
            "core_modules_loaded": len(mods),
            "binaries": {
                "git": shutil.which("git") is not None,
                "code": shutil.which("code") is not None,
            },
            "db_exists": self.memory.db_path.exists(),
            "status": ("HEALTHY" if not missing and len(mods) >= len(CORE_MODULE_REGISTRY)
                       else "ATTENTION"),
        }
        rep_file = self.root_dir / "reports" / "doctor_report.json"
        rep_file.parent.mkdir(parents=True, exist_ok=True)
        rep_file.write_text(json.dumps(report, indent=2), encoding="utf-8")
        # The denominator is the registry's own length, not a hardcoded 20: the
        # module set grows, and "modules=23/20" looks like a bug to the user.
        return (
            f"[DoctorLab] status={report['status']} | python={report['python']} | "
            f"modules={report['core_modules_loaded']}/{len(CORE_MODULE_REGISTRY)} | "
            f"missing_dirs={missing} | report=reports/{rep_file.name}"
        )


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return DoctorLabModule(context)
