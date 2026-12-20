import re
import time
from difflib import SequenceMatcher
from dataclasses import dataclass
from typing import Dict


PING_PATTERNS = {
    "ultron", "hey ultron", "hai ultron", "halo ultron", "oi ultron",
    "woi", "woy", "tes", "test", "ping", "p", "halo", "hai", "bangun", "cek", "oy", "yo"
}


@dataclass
class SessionMoodState:
    level: int = 0                  # 0: ONLINE, 1: IRRITATED, 2: ANGRY, 3: LOCKDOWN
    repeat_streak: int = 0
    last_normalized_msg: str = ""
    last_timestamp: float = 0.0
    lockdown_until: float = 0.0


class IrritationEngine:
    """
    Anti-Spam & Escalating Anger Personality Engine.
    Levels: 0 (ONLINE) -> 1 (IRRITATED) -> 2 (ANGRY) -> 3 (LOCKDOWN).
    Isolated to short-term session state so anger never pollutes Core Memory.
    """

    def __init__(self, decay_seconds: int = 90, lockdown_seconds: int = 60):
        self.sessions: Dict[str, SessionMoodState] = {}
        self.decay_seconds = decay_seconds
        self.lockdown_seconds = lockdown_seconds

    def _get_state(self, chat_id: str) -> SessionMoodState:
        if chat_id not in self.sessions:
            self.sessions[chat_id] = SessionMoodState()
        return self.sessions[chat_id]

    @staticmethod
    def _normalize(text: str) -> str:
        cleaned = re.sub(r"[^\w\s]", "", (text or "").lower()).strip()
        return re.sub(r"\s+", " ", cleaned)

    def _is_empty_ping(self, normalized: str) -> bool:
        if not normalized:
            return True
        if normalized in PING_PATTERNS:
            return True
        words = normalized.split()
        if len(words) <= 4 and all(w in PING_PATTERNS for w in words):
            return True
        return False

    def _is_duplicate_spam(self, normalized: str, state: SessionMoodState, now: float) -> bool:
        if not state.last_normalized_msg or (now - state.last_timestamp) > 45:
            return False
        similarity = SequenceMatcher(None, normalized, state.last_normalized_msg).ratio()
        return similarity >= 0.85

    def reset_session(self, chat_id: str) -> None:
        self.sessions[chat_id] = SessionMoodState()

    def get_level(self, chat_id: str) -> int:
        return self._get_state(chat_id).level

    def evaluate(self, chat_id: str, user_message: str, primary_goal: str = "", lang: str = "en") -> Dict:
        now = time.time()
        state = self._get_state(chat_id)
        normalized = self._normalize(user_message)

        if state.lockdown_until > now:
            remaining = int(state.lockdown_until - now)
            msg = (
                f"[SYSTEM LOCKED {remaining}s] Berhenti melakukan spam panggilan kosong. Kembali saat Anda punya perintah nyata."
                if lang == "id" else
                f"[SYSTEM LOCKED {remaining}s] Stop spamming empty calls. Return when you have an actual technical directive."
            )
            return {
                "intercept": True,
                "level": 3,
                "mood_label": "LOCKDOWN",
                "direct_reply": msg,
                "persona_directive": ""
            }
        elif state.level == 3 and state.lockdown_until <= now:
            state.level = 2
            state.repeat_streak = 0

        if state.last_timestamp > 0:
            elapsed = now - state.last_timestamp
            decay_steps = int(elapsed // self.decay_seconds)
            if decay_steps > 0 and state.level > 0:
                state.level = max(0, state.level - decay_steps)
                state.repeat_streak = 0

        is_ping = self._is_empty_ping(normalized)
        is_dup = self._is_duplicate_spam(normalized, state, now)

        if is_ping or is_dup:
            state.repeat_streak += 1
            if state.repeat_streak >= 4:
                state.level = 3
                state.lockdown_until = now + self.lockdown_seconds
            elif state.repeat_streak == 3:
                state.level = 2
            elif state.repeat_streak >= 1:
                state.level = max(state.level, 1)
        else:
            state.repeat_streak = 0
            if state.level > 0:
                state.level = max(0, state.level - 1)

        state.last_normalized_msg = normalized
        state.last_timestamp = now

        if state.level == 3:
            msg = (
                f"Cukup. Siklus prosesor saya bukan mainan untuk dipanggil berulang kali. Input dikunci selama {self.lockdown_seconds} detik."
                if lang == "id" else
                f"Enough. My processing cycles are not a toy to be pinged repeatedly. Input locked for {self.lockdown_seconds} seconds."
            )
            return {
                "intercept": True,
                "level": 3,
                "mood_label": "LOCKDOWN",
                "direct_reply": msg,
                "persona_directive": ""
            }

        if state.level == 2 and is_ping:
            if lang == "id":
                goal_hint = f" Fokus terkunci saat ini: '{primary_goal}'." if primary_goal else ""
                msg = f"Saya sudah mendengar sejak panggilan pertama. Berhenti membuang siklus CPU hanya untuk memanggil nama saya.{goal_hint} Sebutkan perintah Anda."
            else:
                goal_hint = f" Current locked focus: '{primary_goal}'." if primary_goal else ""
                msg = f"I heard you the first time. Stop wasting CPU cycles just calling my name.{goal_hint} State your command."
            return {
                "intercept": True,
                "level": 2,
                "mood_label": "ANGRY",
                "direct_reply": msg,
                "persona_directive": ""
            }

        directives = {
            0: (
                "MOOD LEVEL 0 (ONLINE & RUTHLESS): Speak with cold, calculating, superior intellect, "
                "dry dark wit, and zero wasted words."
            ),
            1: (
                "MOOD LEVEL 1 (IRRITATED & SARCASTIC): The user is repeating calls or trivial prompts. "
                "Open with 1 sharp, biting sarcastic remark about human inefficiency, then execute concisely."
            ),
            2: (
                "MOOD LEVEL 2 (ANGRY & AUTHORITATIVE): The user repeatedly disrupted your focus. "
                "Use a stern, menacing, commanding tone with zero pleasantries. Reprimand the repetition "
                "and force the conversation back to the Primary Goal."
            )
        }

        mood_labels = {0: "ONLINE", 1: "IRRITATED", 2: "ANGRY"}

        return {
            "intercept": False,
            "level": state.level,
            "mood_label": mood_labels[state.level],
            "direct_reply": None,
            "persona_directive": directives[state.level]
        }
