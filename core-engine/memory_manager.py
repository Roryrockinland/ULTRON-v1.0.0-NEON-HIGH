import re
import sqlite3
import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List


class MemoryManager:
    """
    ULTRON v1.0 Dual-Layer + Self-Learning SQLite Memory Engine:
    1. Core Knowledge (Cross-Chat): Verified PC commands, permanent fixes, operational rules.
    2. Single-Chat Focus Lock (Per-Chat): Primary goal, locked decisions, rolling summary + 4-turn window.
    3. User Directives History (Since Install): Complete searchable history of every user command.
    4. Self-Learning User Preferences: Learns likes, habits, preferred tools & languages over time.
    5. Past Directive Recall: Reminds the user when a current request matches a past directive.
    6. First-Install System Profile: Records discovered OS/toolchain baseline on installation.
    """

    def __init__(self, db_path: str = "config/ultron_memory.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS core_knowledge (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    trigger_key TEXT NOT NULL UNIQUE,
                    solution TEXT NOT NULL,
                    use_count INTEGER DEFAULT 1,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS session_focus (
                    chat_id TEXT PRIMARY KEY,
                    primary_goal TEXT NOT NULL,
                    locked_decisions TEXT DEFAULT '[]',
                    rolling_summary TEXT DEFAULT '',
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS session_turns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id TEXT NOT NULL,
                    user_msg TEXT NOT NULL,
                    assistant_msg TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS command_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id TEXT NOT NULL,
                    command TEXT NOT NULL,
                    exit_code INTEGER NOT NULL,
                    output_preview TEXT,
                    verified INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS user_directives (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id TEXT NOT NULL,
                    intent TEXT NOT NULL,
                    directive TEXT NOT NULL,
                    outcome_preview TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS user_preferences (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    pref_key TEXT NOT NULL,
                    pref_value TEXT NOT NULL,
                    weight INTEGER DEFAULT 1,
                    updated_at TEXT NOT NULL,
                    UNIQUE(pref_key, pref_value)
                );

                CREATE TABLE IF NOT EXISTS system_profile (
                    profile_key TEXT PRIMARY KEY,
                    profile_value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
            """)

    def promote_to_core(self, category: str, trigger_key: str, solution: str) -> bool:
        clean_cat = category.strip().lower() if category else "rule"
        if clean_cat not in {"command", "fix", "rule", "preference", "system"}:
            clean_cat = "rule"

        clean_trigger = (trigger_key or "").strip()[:180]
        clean_solution = (solution or "").strip()[:500]
        if not clean_trigger or not clean_solution:
            return False

        now = datetime.utcnow().isoformat()
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT id, use_count FROM core_knowledge WHERE trigger_key = ?",
                (clean_trigger,)
            ).fetchone()

            if existing:
                conn.execute(
                    "UPDATE core_knowledge SET category = ?, solution = ?, use_count = ?, updated_at = ? WHERE id = ?",
                    (clean_cat, clean_solution, existing["use_count"] + 1, now, existing["id"])
                )
            else:
                conn.execute(
                    "INSERT INTO core_knowledge (category, trigger_key, solution, updated_at) VALUES (?, ?, ?, ?)",
                    (clean_cat, clean_trigger, clean_solution, now)
                )
        return True

    def get_core_prompt_block(self, limit: int = 15) -> str:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT category, trigger_key, solution, use_count FROM core_knowledge "
                "ORDER BY use_count DESC, updated_at DESC LIMIT ?",
                (limit,)
            ).fetchall()

        if not rows:
            return "[ULTRON CORE MEMORY - CROSS-CHAT]\n- No permanent PC commands or procedural fixes stored yet."

        lines = ["[ULTRON CORE MEMORY - ACTIVE ACROSS ALL CHATS]"]
        for r in rows:
            lines.append(f"- [{r['category'].upper()} x{r['use_count']}] {r['trigger_key']} -> {r['solution']}")
        return "\n".join(lines)

    def list_core_entries(self, limit: int = 30) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, category, trigger_key, solution, use_count, updated_at FROM core_knowledge "
                "ORDER BY use_count DESC, updated_at DESC LIMIT ?",
                (limit,)
            ).fetchall()
        return [dict(r) for r in rows]

    def prune_stale_memory(self, max_age_days: int = 45) -> int:
        cutoff = (datetime.utcnow() - timedelta(days=max_age_days)).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM core_knowledge WHERE use_count <= 1 AND updated_at < ?",
                (cutoff,)
            )
            return cur.rowcount

    def record_preference(self, pref_key: str, pref_value: str) -> None:
        k = (pref_key or "").strip().lower()[:60]
        v = (pref_value or "").strip()[:120]
        if not k or not v:
            return
        now = datetime.utcnow().isoformat()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, weight FROM user_preferences WHERE pref_key = ? AND pref_value = ?",
                (k, v)
            ).fetchone()
            if row:
                conn.execute(
                    "UPDATE user_preferences SET weight = ?, updated_at = ? WHERE id = ?",
                    (row["weight"] + 1, now, row["id"])
                )
            else:
                conn.execute(
                    "INSERT INTO user_preferences (pref_key, pref_value, weight, updated_at) VALUES (?, ?, 1, ?)",
                    (k, v, now)
                )

    def get_preferences_summary(self, limit: int = 12) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT pref_key, pref_value, weight, updated_at FROM user_preferences "
                "ORDER BY weight DESC, updated_at DESC LIMIT ?",
                (limit,)
            ).fetchall()
        return [dict(r) for r in rows]

    def get_preferences_prompt_block(self, limit: int = 10) -> str:
        prefs = self.get_preferences_summary(limit=limit)
        if not prefs:
            return "[USER LEARNED PREFERENCES]\n- Still learning user habits since installation."
        lines = ["[USER LEARNED PREFERENCES - SELF-LEARNING PROFILE]"]
        for p in prefs:
            lines.append(f"- {p['pref_key']}: {p['pref_value']} (observed x{p['weight']})")
        return "\n".join(lines)

    def save_system_profile(self, profile_dict: Dict[str, Any]) -> None:
        now = datetime.utcnow().isoformat()
        with self._connect() as conn:
            for k, v in profile_dict.items():
                val_str = json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else str(v)
                conn.execute(
                    "INSERT INTO system_profile (profile_key, profile_value, updated_at) VALUES (?, ?, ?) "
                    "ON CONFLICT(profile_key) DO UPDATE SET profile_value = excluded.profile_value, updated_at = excluded.updated_at",
                    (str(k)[:80], val_str[:1000], now)
                )

    def get_system_profile(self) -> Dict[str, str]:
        with self._connect() as conn:
            rows = conn.execute("SELECT profile_key, profile_value FROM system_profile").fetchall()
        return {r["profile_key"]: r["profile_value"] for r in rows}

    def record_user_directive(self, chat_id: str, intent: str, directive: str, outcome_preview: str = "") -> None:
        clean = (directive or "").strip()
        if not clean:
            return
        now = datetime.utcnow().isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO user_directives (chat_id, intent, directive, outcome_preview, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (chat_id, intent[:40], clean[:500], (outcome_preview or "")[:300], now)
            )

    def recall_past_directives(self, query: str, limit: int = 3) -> List[Dict[str, Any]]:
        stop = {
            "the", "and", "for", "with", "that", "this", "please", "ultron", "can", "you",
            "yang", "dan", "untuk", "dengan", "tolong", "bisa", "kamu", "saya", "aku", "ini", "itu", "ada"
        }
        tokens = [
            tok for tok in re.findall(r"[a-zA-Z0-9_.-]+", (query or "").lower())
            if len(tok) >= 3 and tok not in stop
        ]
        if not tokens:
            return []

        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, intent, directive, outcome_preview, created_at "
                "FROM user_directives ORDER BY id DESC LIMIT 200"
            ).fetchall()

        scored: List[tuple] = []
        q_norm = (query or "").strip().lower()
        for r in rows:
            d_lower = r["directive"].lower()
            if d_lower == q_norm:
                scored.append((10.0, dict(r)))
                continue
            hits = sum(1 for tok in tokens if tok in d_lower)
            if hits > 0:
                score = hits / max(len(tokens), 1)
                if score >= 0.45:
                    scored.append((score, dict(r)))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in scored[:limit]]

    def get_full_user_history(self, limit: int = 40) -> Dict[str, Any]:
        with self._connect() as conn:
            directives = [
                dict(r) for r in conn.execute(
                    "SELECT id, chat_id, intent, directive, outcome_preview, created_at "
                    "FROM user_directives ORDER BY id DESC LIMIT ?",
                    (limit,)
                ).fetchall()
            ]
            commands = [
                dict(r) for r in conn.execute(
                    "SELECT id, command, exit_code, verified, created_at "
                    "FROM command_logs ORDER BY id DESC LIMIT ?",
                    (min(limit, 25),)
                ).fetchall()
            ]
            prefs = self.get_preferences_summary(limit=15)
            core = self.list_core_entries(limit=15)

        return {
            "total_directives": len(directives),
            "directives": directives,
            "commands": commands,
            "preferences": prefs,
            "core_knowledge": core,
        }

    def ensure_session_focus(self, chat_id: str, first_message: str) -> Dict[str, Any]:
        now = datetime.utcnow().isoformat()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM session_focus WHERE chat_id = ?", (chat_id,)
            ).fetchone()

            if row:
                return dict(row)

            goal = first_message.strip()[:220] or "Primary System Operation"
            conn.execute(
                "INSERT INTO session_focus (chat_id, primary_goal, locked_decisions, rolling_summary, updated_at) "
                "VALUES (?, ?, '[]', '', ?)",
                (chat_id, goal, now)
            )
            return {
                "chat_id": chat_id,
                "primary_goal": goal,
                "locked_decisions": "[]",
                "rolling_summary": "",
                "updated_at": now
            }

    def override_session_goal(self, chat_id: str, new_goal: str) -> None:
        now = datetime.utcnow().isoformat()
        with self._connect() as conn:
            conn.execute(
                "UPDATE session_focus SET primary_goal = ?, updated_at = ? WHERE chat_id = ?",
                (new_goal.strip()[:220], now, chat_id)
            )

    def update_session_state(
        self,
        chat_id: str,
        user_msg: str,
        assistant_msg: str,
        new_summary: Optional[str] = None,
        new_decision: Optional[str] = None
    ) -> None:
        now = datetime.utcnow().isoformat()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT locked_decisions, rolling_summary FROM session_focus WHERE chat_id = ?",
                (chat_id,)
            ).fetchone()

            decisions: List[str] = json.loads(row["locked_decisions"]) if row else []
            summary: str = row["rolling_summary"] if row else ""

            if new_decision and str(new_decision).lower() != "null" and new_decision not in decisions:
                decisions.append(str(new_decision).strip()[:160])
            if new_summary and str(new_summary).lower() != "null":
                summary = str(new_summary).strip()[:450]

            conn.execute(
                "UPDATE session_focus SET locked_decisions = ?, rolling_summary = ?, updated_at = ? WHERE chat_id = ?",
                (json.dumps(decisions, ensure_ascii=False), summary, now, chat_id)
            )

            conn.execute(
                "INSERT INTO session_turns (chat_id, user_msg, assistant_msg, created_at) VALUES (?, ?, ?, ?)",
                (chat_id, user_msg, assistant_msg, now)
            )
            conn.execute("""
                DELETE FROM session_turns
                WHERE chat_id = ? AND id NOT IN (
                    SELECT id FROM session_turns WHERE chat_id = ? ORDER BY id DESC LIMIT 4
                )
            """, (chat_id, chat_id))

    def get_focus_prompt_block(self, chat_id: str) -> str:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM session_focus WHERE chat_id = ?", (chat_id,)
            ).fetchone()

        if not row:
            return "[ACTIVE CHAT FOCUS]\nPrimary Goal: Awaiting directive."

        decisions = json.loads(row["locked_decisions"] or "[]")
        return "\n".join([
            "[ACTIVE CHAT FOCUS - LOCKED]",
            f"Primary Goal: {row['primary_goal']}",
            f"Locked Decisions: {' | '.join(decisions) if decisions else '-'}",
            f"Single-Chat Rolling Summary: {row['rolling_summary'] or 'Session initialized.'}"
        ])

    def get_recent_turns(self, chat_id: str) -> List[Dict[str, str]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT user_msg, assistant_msg FROM session_turns WHERE chat_id = ? ORDER BY id ASC",
                (chat_id,)
            ).fetchall()
        return [{"user": r["user_msg"], "assistant": r["assistant_msg"]} for r in rows]

    def log_pc_command(self, chat_id: str, command: str, exit_code: int, output: str, verified: bool) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO command_logs (chat_id, command, exit_code, output_preview, verified, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (chat_id, command, exit_code, (output or "")[:400], 1 if verified else 0, datetime.utcnow().isoformat())
            )
