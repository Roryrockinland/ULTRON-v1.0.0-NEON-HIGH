from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Tuple

PROTECTED_PREFIXES: Tuple[str, ...] = (
    ".env",
    "config/ultron_memory.db",
    "config/ultron_vault.enc",
    "config/offline_ai_config.json",
    "workspace",
    "captures",
    "backups",
    "reports",
    ".venv",
    ".venv-ultron",
)

SECRET_ENV_KEYS: Tuple[str, ...] = (
    "GEMINI_API_KEY",
    "CLASSAI_API_KEY",
    "NVIDIA_API_KEY",
    "DEEPSEEK_API_KEY",
    "QWEN_API_KEY",
    "EMAIL_APP_PASSWORD",
    "SMTP_PASSWORD",
    # Home Assistant bearer token: it grants full control of the user's smart
    # home, so it must be redacted exactly like an API key.
    "HOME_ASSISTANT_TOKEN",
    "HOME_ASSISTANT_URL",
    "ULTRON_TTS_VOICE",
)


class SandboxGuard:
    """Centralized security guard for path protection, workspace confinement, and secret redaction."""

    def __init__(self, root_dir: Path) -> None:
        self.root_dir = Path(root_dir).resolve()

    def is_protected_path(self, rel_path: str) -> bool:
        """Return True if a relative path belongs to protected user data or secrets."""
        norm = rel_path.replace("\\", "/")
        while norm.startswith("./") or norm.startswith("/"):
            norm = norm[2:] if norm.startswith("./") else norm[1:]
        if norm == ".env" or norm.startswith(".env."):
            return True
        for pref in PROTECTED_PREFIXES:
            if norm == pref or norm.startswith(pref + "/"):
                return True
        return False

    def resolve_safe_path(self, relative_target: str, base_subdir: str = "workspace") -> Path:
        """Resolve a user target safely inside a confined base subdirectory."""
        base = (self.root_dir / base_subdir).resolve()
        base.mkdir(parents=True, exist_ok=True)
        candidate = (base / relative_target).resolve()
        if candidate != base and base not in candidate.parents:
            raise PermissionError(f"Path traversal blocked outside {base_subdir}/: {relative_target}")
        return candidate

    @staticmethod
    def redact_secrets(text: str) -> str:
        """Mask known environment secrets and common API key token prefixes."""
        cleaned = text or ""
        for key in SECRET_ENV_KEYS:
            val = os.getenv(key, "").strip()
            if val and len(val) >= 6:
                cleaned = cleaned.replace(val, f"[{key}_REDACTED]")
        cleaned = re.sub(
            r"\b(?:AIza[0-9A-Za-z\-_]{20,}|sk-[0-9A-Za-z\-_]{16,}|nvapi-[0-9A-Za-z\-_]{16,})\b",
            "[API_KEY_REDACTED]",
            cleaned,
        )
        return cleaned
