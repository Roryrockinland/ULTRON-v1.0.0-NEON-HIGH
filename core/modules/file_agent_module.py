"""
ULTRON FILE AGENT MODULE — /files, /scan, /find.

Wraps core/engine/file_agent.py so the agent is reachable both as a chat
command and through the natural-language router. Keeping the heavy logic in the
engine (not the module) means the router can call it directly without the
module contract getting in the way.
"""

from __future__ import annotations

import shlex
from typing import Any, Dict

from core.engine.module_loader import BaseCoreModule
from core.engine import file_agent


class FileAgentModule(BaseCoreModule):
    name = "file_agent"
    description = "Scan, find, inspect, open and run files and folders on disk."
    commands = ("/files", "/scan", "/find")

    def health_check(self) -> Dict[str, Any]:
        return {"module": self.name, "status": "OK", "detail": "file agent ready"}

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        try:
            parts = shlex.split(args) if args.strip() else []
        except ValueError:
            parts = args.split()

        sub = (command or "").lstrip("/").lower()
        if sub == "scan":
            parts = ["scan", *parts]
        elif sub == "find":
            parts = ["find", *parts]

        if not parts:
            return ("[FILE AGENT] Usage: /files scan <path> | /files find <name> | "
                    "/files open <path> | /files run <script> | /files tree <path>")

        action = parts[0]
        rest = " ".join(parts[1:]) if len(parts) > 1 else ("" if action != "scan" else ".")
        result = file_agent.dispatch(action, rest)
        return self._render(action, result)

    def _render(self, action: str, result: Dict[str, Any]) -> str:
        if not result.get("ok"):
            return f"[FILE AGENT] {result.get('message', 'Failed.')}"

        action = action.lower()
        if action in {"scan", "ls", "list", "isi"}:
            kinds = ", ".join(f"{k}:{v}" for k, v in sorted(result.get("kinds", {}).items()))
            lines = [f"[SCAN] {result['path']}  ({result.get('folders', 0)} folders, "
                     f"{result.get('files', 0)} files{(' — ' + kinds) if kinds else ''})"]
            for entry in result.get("entries", [])[:30]:
                suffix = "/" if entry["type"] == "dir" else ""
                lines.append(f"  {entry['name']}{suffix}")
            if result.get("truncated"):
                lines.append("  ... (truncated)")
            return "\n".join(lines)

        if action in {"find", "cari", "locate", "where"}:
            if not result.get("count"):
                return f"[FIND] No file matching '{result['needle']}' under {result['root']}."
            lines = [f"[FIND] {result['count']} match(es) for '{result['needle']}':"]
            for hit in result.get("hits", [])[:15]:
                lines.append(f"  {hit['path']}")
            return "\n".join(lines)

        if action in {"tree", "outline"}:
            return "[TREE] " + result["path"] + "\n" + "\n".join(result.get("lines", []))

        if action == "run":
            if result.get("ok"):
                out = (result.get("stdout") or "").strip()
                return f"[RUN] {result['path']} finished (exit {result.get('returncode')})." + (
                    f"\n{out[:800]}" if out else "")
            err = (result.get("stderr") or result.get("message") or "").strip()
            return f"[RUN] Failed: {err[:400]}"

        if action in {"open", "buka"}:
            return f"[OPEN] {result.get('message', 'Opened.')}"

        if action in {"info", "stat"}:
            return (f"[INFO] {result['path']}\n  kind: {result['kind']}\n"
                    f"  size: {result['size_human']}")

        return f"[FILE AGENT] {result}"


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return FileAgentModule(context)
