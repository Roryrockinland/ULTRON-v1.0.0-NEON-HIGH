from __future__ import annotations

import ast
import json
import shlex
import shutil
from typing import Any, Dict, List

from core.engine.module_loader import BaseCoreModule


class DevLabModule(BaseCoreModule):
    name = "dev_lab"
    description = "Local developer toolkit: AST syntax verification, git/vscode checks, and audit reports."
    commands = ("/dev",)

    def health_check(self) -> Dict[str, Any]:
        return {
            "module": self.name,
            "status": "OK",
            "detail": f"git={shutil.which('git') is not None}, vscode={shutil.which('code') is not None}",
        }

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        parts = shlex.split(args) if args.strip() else ["status"]
        sub = parts[0].lower()

        if sub == "status":
            ws_files = list((self.root_dir / "workspace").rglob("*.py"))
            return (
                f"[DevLab] git={shutil.which('git') is not None}, code={shutil.which('code') is not None}, "
                f"workspace_py_files={len(ws_files)}"
            )

        if sub in {"check", "audit"}:
            target = self.root_dir / (parts[1] if len(parts) > 1 else "core")
            if not target.exists():
                return f"[DevLab] Path not found: {target}"
            errors: List[str] = []
            checked = 0
            for pf in sorted(target.rglob("*.py")):
                checked += 1
                try:
                    ast.parse(pf.read_text(encoding="utf-8"), filename=str(pf))
                except SyntaxError as exc:
                    errors.append(f"{pf.name}:{exc.lineno} {exc.msg}")
            rep = self.root_dir / "reports" / "dev_ast_report.json"
            rep.parent.mkdir(parents=True, exist_ok=True)
            rep.write_text(json.dumps({"checked": checked, "errors": errors}, indent=2), encoding="utf-8")
            status = "PASS" if not errors else f"FAIL ({len(errors)} errors)"
            return f"[DevLab] AST Audit {status} | files={checked} | report=reports/{rep.name}"

        return "[DevLab] Usage: /dev status | check [subdir]"


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return DevLabModule(context)
