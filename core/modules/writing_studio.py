from __future__ import annotations

import re
import time
from typing import Any, Dict

from core.engine.module_loader import BaseCoreModule

COMMON_TYPOS = {
    "calenfar": "calendar",
    "biss": "bisa",
    "teh": "the",
    "recieve": "receive",
    "seperate": "separate",
    "tidk": "tidak",
    "yg": "yang",
    "dgn": "dengan",
    "utk": "untuk",
}


class WritingStudioModule(BaseCoreModule):
    name = "writing_studio"
    description = "Offline proofreader and document drafting studio saving to workspace/writing/."
    commands = ("/write", "/proofread")

    def health_check(self) -> Dict[str, Any]:
        out_dir = self.root_dir / "workspace" / "writing"
        out_dir.mkdir(parents=True, exist_ok=True)
        return {"module": self.name, "status": "OK", "detail": "dir=workspace/writing"}

    @staticmethod
    def _proofread(text: str) -> str:
        fixed = text.strip()
        for bad, good in COMMON_TYPOS.items():
            fixed = re.sub(rf"\b{re.escape(bad)}\b", good, fixed, flags=re.IGNORECASE)
        fixed = re.sub(r"\s+", " ", fixed)
        if fixed and fixed[0].islower():
            fixed = fixed[0].upper() + fixed[1:]
        return fixed

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        cmd = command.lstrip("/").lower()
        raw = (args or "").strip()

        if cmd == "proofread":
            if not raw:
                return "[WritingStudio] Usage: /proofread <text>"
            corrected = self._proofread(raw)
            return f"[WritingStudio // Proofread]\nOriginal : {raw}\nRefined  : {corrected}"

        if not raw or raw.lower() == "list":
            wdir = self.root_dir / "workspace" / "writing"
            files = sorted(p.name for p in wdir.glob("*.md"))
            return f"[WritingStudio] Saved drafts ({len(files)}): " + (", ".join(files) if files else "none")

        if "|" in raw:
            title, body = [p.strip() for p in raw.split("|", 1)]
        else:
            title, body = f"draft_{int(time.time())}", raw

        safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", title).strip("_") or f"draft_{int(time.time())}"
        if not safe_name.endswith(".md"):
            safe_name += ".md"
        target = self.guard.resolve_safe_path(f"writing/{safe_name}", base_subdir="workspace")
        target.write_text(f"# {title}\n\n{self._proofread(body)}\n", encoding="utf-8")
        return f"[WritingStudio] Saved draft -> workspace/writing/{safe_name}"


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return WritingStudioModule(context)
