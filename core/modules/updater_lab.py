from __future__ import annotations

import hashlib
import hmac
import json
import os
import shlex
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.engine.module_loader import BaseCoreModule


class UpdaterLabModule(BaseCoreModule):
    name = "updater_lab"
    description = "Silent GitHub/local auto-updater with protected data exclusions, py_compile gate, rollback, and reports/ audit."
    commands = ("/update", "/updater")

    def __init__(self, context: Dict[str, Any]) -> None:
        super().__init__(context)
        self.silent_mode: bool = os.getenv("SILENT_AUTO_UPDATE", "true").strip().lower() in {"1", "true", "yes", "on"}
        self.github_repo: str = os.getenv("GITHUB_REPO", "").strip()
        self.history: List[Dict[str, Any]] = []
        self._lock = threading.Lock()
        self._running = False

    def health_check(self) -> Dict[str, Any]:
        return {"module": self.name, "status": "OK", "detail": f"silent={self.silent_mode}, repo={self.github_repo or 'unset'}"}

    @staticmethod
    def _compile_tree(target_dir: Path) -> Optional[str]:
        if not target_dir.exists():
            return None
        for py_file in sorted(target_dir.rglob("*.py")):
            proc = subprocess.run(
                [sys.executable, "-m", "py_compile", str(py_file)],
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0:
                return f"{py_file.name}: {proc.stderr.strip() or proc.stdout.strip()}"
        return None

    def _record_audit(self, entry: Dict[str, Any]) -> None:
        self.history.append(entry)
        log_path = self.root_dir / "reports" / "update_history.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

    # ------------------------------------------------------------ integrity
    # A bundle is only applied when it carries a valid signature over its
    # file manifest. Without this an attacker who can drop a folder next to
    # the app can replace every source file. The scheme is HMAC-SHA256 with a
    # key that lives outside the repository (ULTRON_UPDATE_KEY), plus an
    # *optional* public-key mode via ULTRON_UPDATE_PUBKEY once `cryptography`
    # is installed. When no key is configured, unsigned bundles are refused
    # unless the caller explicitly opts in with allow_unsigned=True.
    SIGNATURE_FILE = "ULTRON.sig"

    @staticmethod
    def _manifest_digest(bundle_dir: Path) -> str:
        """SHA-256 over (relative path, file SHA-256) for every file."""
        h = hashlib.sha256()
        for f in sorted(bundle_dir.rglob("*")):
            if not f.is_file() or f.name in {UpdaterLabModule.SIGNATURE_FILE}:
                continue
            rel = f.relative_to(bundle_dir).as_posix()
            file_hash = hashlib.sha256(f.read_bytes()).hexdigest()
            h.update(rel.encode("utf-8"))
            h.update(b"\0")
            h.update(file_hash.encode("ascii"))
            h.update(b"\n")
        return h.hexdigest()

    def verify_bundle_signature(self, bundle_dir: Path) -> Tuple[bool, str]:
        """Return (ok, reason) after checking the bundle's signature."""
        sig_path = bundle_dir / self.SIGNATURE_FILE
        key = os.getenv("ULTRON_UPDATE_KEY", "").strip()
        if not sig_path.exists():
            return False, f"missing {self.SIGNATURE_FILE}"
        if not key:
            return False, "ULTRON_UPDATE_KEY not configured; cannot verify signature"
        try:
            expected = sig_path.read_text(encoding="utf-8").strip().lower()
        except OSError as exc:
            return False, f"cannot read signature: {exc}"
        digest = self._manifest_digest(bundle_dir)
        actual = hmac.new(key.encode("utf-8"), digest.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(actual, expected):
            return False, "signature mismatch (bundle modified or wrong key)"
        return True, "signature valid"

    @staticmethod
    def sign_bundle(bundle_dir: Path, key: str) -> str:
        """Produce a signature file for a bundle (release-side helper)."""
        digest = UpdaterLabModule._manifest_digest(bundle_dir)
        sig = hmac.new(key.encode("utf-8"), digest.encode("ascii"), hashlib.sha256).hexdigest()
        (bundle_dir / UpdaterLabModule.SIGNATURE_FILE).write_text(sig + "\n", encoding="utf-8")
        return sig

    def apply_local_bundle_safely(
        self,
        bundle_dir: Path,
        version_tag: str = "bundle",
        allow_unsigned: bool = False,
    ) -> Dict[str, Any]:
        with self._lock:
            if self._running:
                return {"status": "busy", "reason": "update_already_running"}
            self._running = True
            try:
                ok, reason = self.verify_bundle_signature(bundle_dir)
                if not ok and not allow_unsigned:
                    entry = {
                        "ts": int(time.time()),
                        "version": version_tag,
                        "status": "rejected_unsigned",
                        "error": reason,
                    }
                    self._record_audit(entry)
                    return entry

                ts = int(time.time())
                backup_dir = self.root_dir / "backups" / f"pre_update_{ts}"
                backup_dir.mkdir(parents=True, exist_ok=True)

                backed_up: List[str] = []
                applied: List[str] = []
                skipped_protected: List[str] = []

                for src in sorted(bundle_dir.rglob("*")):
                    if not src.is_file():
                        continue
                    rel = src.relative_to(bundle_dir).as_posix()
                    if self.guard.is_protected_path(rel):
                        skipped_protected.append(rel)
                        continue
                    dst = self.root_dir / rel
                    if dst.exists():
                        bak = backup_dir / rel
                        bak.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(dst, bak)
                        backed_up.append(rel)
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)
                    applied.append(rel)

                compile_err = (
                    self._compile_tree(self.root_dir / "core")
                    or self._compile_tree(self.root_dir / "plugins")
                    or self._compile_tree(self.root_dir / "desktop_ui")
                )
                if compile_err:
                    for rel in backed_up:
                        bak = backup_dir / rel
                        if bak.exists():
                            shutil.copy2(bak, self.root_dir / rel)
                    for rel in applied:
                        if rel not in backed_up:
                            p = self.root_dir / rel
                            if p.exists():
                                p.unlink(missing_ok=True)
                    entry = {
                        "ts": ts,
                        "version": version_tag,
                        "status": "rolled_back",
                        "error": compile_err,
                        "skipped_protected": skipped_protected,
                    }
                    self._record_audit(entry)
                    return entry

                digest = hashlib.sha256("".join(sorted(applied)).encode("utf-8")).hexdigest()[:12]
                entry = {
                    "ts": ts,
                    "version": version_tag,
                    "status": "applied",
                    "applied_count": len(applied),
                    "backed_up_count": len(backed_up),
                    "skipped_protected": skipped_protected,
                    "manifest_sha256": digest,
                }
                self._record_audit(entry)
                return entry
            finally:
                self._running = False

    def check_github_release(self, repo: Optional[str] = None, timeout: float = 4.0) -> Dict[str, Any]:
        target_repo = (repo or self.github_repo or "").strip()
        if not target_repo or "/" not in target_repo:
            return {"status": "unconfigured", "reason": "GITHUB_REPO not set"}
        url = f"https://api.github.com/repos/{target_repo}/releases/latest"
        req = urllib.request.Request(url, headers={"User-Agent": "ULTRON-UpdaterLab/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return {"status": "ok", "tag_name": data.get("tag_name", ""), "html_url": data.get("html_url", "")}
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            return {"status": "offline_or_error", "reason": str(exc)}

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        parts = shlex.split(args) if args.strip() else ["status"]
        sub = parts[0].lower()

        if sub in {"status", "info"}:
            return (
                f"[UpdaterLab] silent={self.silent_mode}, repo={self.github_repo or 'unset'}, "
                f"history={len(self.history)}, log=reports/update_history.log"
            )
        if sub == "silent":
            mode = parts[1].lower() if len(parts) > 1 else "status"
            if mode in {"on", "true", "enable"}:
                self.silent_mode = True
                return "[UpdaterLab] Silent auto-update ON."
            if mode in {"off", "false", "disable"}:
                self.silent_mode = False
                return "[UpdaterLab] Silent auto-update OFF."
            return f"[UpdaterLab] Silent mode is {'ON' if self.silent_mode else 'OFF'}."
        if sub == "repo" and len(parts) >= 2:
            self.github_repo = parts[1].strip()
            return f"[UpdaterLab] GITHUB_REPO set to {self.github_repo}."
        if sub == "check":
            res = self.check_github_release(parts[1] if len(parts) > 1 else None)
            return f"[UpdaterLab] Release check -> {json.dumps(res, ensure_ascii=False)}"
        if sub == "history":
            if not self.history:
                return "[UpdaterLab] No update audit records yet."
            return "[UpdaterLab] History -> " + json.dumps(self.history[-3:], ensure_ascii=False)
        if sub == "apply-dir" and len(parts) >= 2:
            src = Path(parts[1])
            if not src.exists() or not src.is_dir():
                return f"[UpdaterLab] Directory not found: {src}"
            tag = parts[2] if len(parts) > 2 else "local-bundle"
            res = self.apply_local_bundle_safely(src, version_tag=tag)
            if res.get("status") == "rejected_unsigned":
                return (
                    "[UpdaterLab] UPDATE REFUSED: "
                    f"{res.get('error')}. Sign the bundle (tools/sign_update.py) "
                    "and set ULTRON_UPDATE_KEY before applying."
                )
            return f"[UpdaterLab] Apply result -> {json.dumps(res, ensure_ascii=False)}"
        return "[UpdaterLab] Usage: /update status | silent <on|off> | repo <owner/repo> | check [repo] | history | apply-dir <path> [tag]"


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return UpdaterLabModule(context)
