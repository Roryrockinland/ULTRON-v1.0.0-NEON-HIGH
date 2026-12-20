from __future__ import annotations

import hashlib
import shlex
import shutil
import time
from typing import Any, Dict

from core.engine.module_loader import BaseCoreModule


class VaultBackupModule(BaseCoreModule):
    name = "vault_backup"
    description = "Local SQLite memory & config backup manager storing snapshots inside backups/."
    commands = ("/backup",)

    def __init__(self, context: Dict[str, Any]) -> None:
        super().__init__(context)
        self.backup_dir = self.root_dir / "backups"
        self.backup_dir.mkdir(parents=True, exist_ok=True)

    def health_check(self) -> Dict[str, Any]:
        snaps = [p for p in self.backup_dir.iterdir() if not p.name.startswith(".")]
        return {"module": self.name, "status": "OK", "detail": f"backups={len(snaps)}, dir=backups/"}

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        parts = shlex.split(args) if args.strip() else ["list"]
        sub = parts[0].lower()

        if sub in {"list", "status"}:
            snaps = sorted(p.name for p in self.backup_dir.iterdir() if not p.name.startswith("."))
            return f"[VaultBackup] Snapshots ({len(snaps)}): " + (", ".join(snaps[-8:]) if snaps else "none")

        if sub in {"create", "now", "run"}:
            db = self.memory.db_path
            if not db.exists():
                return "[VaultBackup] Memory DB not initialized yet."
            ts = int(time.time())
            dst = self.backup_dir / f"ultron_memory_{ts}.db"
            shutil.copy2(db, dst)
            sha = hashlib.sha256(dst.read_bytes()).hexdigest()[:12]
            return f"[VaultBackup] Backup created -> backups/{dst.name} (sha256={sha})"

        return "[VaultBackup] Usage: /backup list | create"


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return VaultBackupModule(context)
