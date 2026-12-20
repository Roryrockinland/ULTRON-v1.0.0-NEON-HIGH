from __future__ import annotations

import json
import shlex
from typing import Any, Dict

from core.engine.module_loader import BaseCoreModule


class MemoryCoreModule(BaseCoreModule):
    """
    Unified interface to ULTRON's SQLite MemoryManager:
      - Manual knowledge teaching (/teach, /knowledge)
      - User tastes, likes, dislikes, and style (/prefer, /like, /dislike, /profile)
      - Search, export, and forget (/memory, /forget)
    """

    name = "memory_core"
    description = "Manual user knowledge teaching, taste profile, cross-session memory, and recall."
    commands = ("/memory", "/teach", "/prefer", "/like", "/dislike", "/profile", "/forget", "/knowledge")

    def health_check(self) -> Dict[str, Any]:
        manual_count = len(self.memory.list_manual_knowledge(limit=200))
        core_count = len(self.memory.list_core_entries(limit=200))
        return {
            "module": self.name,
            "status": "OK",
            "detail": f"manual={manual_count}, core={core_count}, db={self.memory.db_path.name}",
        }

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        cmd = command.lstrip("/").lower()
        raw = (args or "").strip()

        if cmd == "profile":
            return self.memory.get_user_profile_summary(lang=lang)

        if cmd == "like":
            if not raw:
                return "[MemoryCore] Usage: /like <something you enjoy or prefer>"
            res = self.memory.teach_knowledge(topic=raw[:60], content=raw, kind="like", source="manual", priority=6)
            return f"[MemoryCore] Disimpan ke kesukaan user -> {res['content']}" if lang == "id" else f"[MemoryCore] Saved to user likes -> {res['content']}"

        if cmd == "dislike":
            if not raw:
                return "[MemoryCore] Usage: /dislike <something you want ULTRON to avoid>"
            res = self.memory.teach_knowledge(topic=raw[:60], content=raw, kind="dislike", source="manual", priority=7)
            return f"[MemoryCore] Disimpan ke hal yang tidak disukai user -> {res['content']}" if lang == "id" else f"[MemoryCore] Saved to user dislikes -> {res['content']}"

        if cmd == "prefer":
            if not raw:
                return "[MemoryCore] Usage: /prefer <key> | <value>  (or /prefer <style preference>)"
            if "|" in raw:
                k, v = [p.strip() for p in raw.split("|", 1)]
            elif "=" in raw:
                k, v = [p.strip() for p in raw.split("=", 1)]
            else:
                k, v = "style", raw
            res = self.memory.teach_knowledge(topic=k, content=v, kind="style", source="manual", priority=7)
            return f"[MemoryCore] Preferensi user diperbarui: {res['topic']} = {res['content']}" if lang == "id" else f"[MemoryCore] User preference updated: {res['topic']} = {res['content']}"

        if cmd in {"teach", "knowledge"}:
            if not raw or raw.lower() in {"list", "view"}:
                return self.memory.get_user_profile_summary(lang=lang)
            if raw.lower().startswith("search "):
                q = raw[7:].strip()
                hits = self.memory.search_knowledge(q, limit=8)
                if not hits:
                    return f"[MemoryCore] Tidak ditemukan pengetahuan untuk '{q}'." if lang == "id" else f"[MemoryCore] No knowledge found for '{q}'."
                lines = [f"[MemoryCore] Hasil pencarian '{q}':"]
                for h in hits:
                    title = h.get("topic") or h.get("trigger_key") or h.get("pref_key")
                    body = h.get("content") or h.get("solution") or h.get("pref_value")
                    lines.append(f"  - [{h['layer']}] {title}: {body}")
                return "\n".join(lines)
            if "|" in raw:
                topic, content = [p.strip() for p in raw.split("|", 1)]
            elif ":" in raw:
                topic, content = [p.strip() for p in raw.split(":", 1)]
            else:
                topic, content = raw[:48], raw
            res = self.memory.teach_knowledge(topic=topic, content=content, kind="knowledge", source="manual", priority=8)
            if not res.get("ok"):
                return f"[MemoryCore] {res.get('error')}"
            return (
                f"[MemoryCore] Pengetahuan manual dipelajari -> [{res['topic']}] {res['content']}"
                if lang == "id"
                else f"[MemoryCore] Manual knowledge learned -> [{res['topic']}] {res['content']}"
            )

        if cmd == "forget":
            if not raw:
                return "[MemoryCore] Usage: /forget <keyword>"
            removed = self.memory.forget_knowledge(raw)
            return (
                f"[MemoryCore] Menghapus {removed} entri memori terkait '{raw}'."
                if lang == "id"
                else f"[MemoryCore] Removed {removed} memory entry(ies) matching '{raw}'."
            )

        parts = shlex.split(raw) if raw else ["view"]
        sub = parts[0].lower()
        if sub in {"view", "status", "list"}:
            return self.memory.get_user_profile_summary(lang=lang)
        if sub == "search" and len(parts) >= 2:
            q = " ".join(parts[1:])
            hits = self.memory.search_knowledge(q, limit=8)
            return f"[MemoryCore] Matches ({len(hits)}): " + json.dumps(hits, ensure_ascii=False)
        if sub == "export":
            out = self.root_dir / "reports" / "memory_knowledge_export.json"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(self.memory.export_knowledge_json(), encoding="utf-8")
            return f"[MemoryCore] Exported knowledge snapshot to reports/{out.name}"
        return "[MemoryCore] Usage: /memory view|search <q>|export | /teach topic | content | /like <x> | /dislike <x> | /prefer k | v | /profile | /forget <kw>"


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return MemoryCoreModule(context)
