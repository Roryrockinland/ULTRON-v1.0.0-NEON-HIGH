from __future__ import annotations

import shlex
import time
from typing import Any, Dict, List

from core.engine.module_loader import BaseCoreModule


class VoiceEngineModule(BaseCoreModule):
    """
    Unified Voice-to-Voice & Room-Conversation Controller (UNLOCKED for tuning):
      - Shares the live `desktop_ui.voice_engine.UltronVoiceEngine` instance when attached.
      - Supports full Voice-to-Voice round-trip (STT -> RouterEngine -> Spoken Normalization -> TTS + Mouth Lip-Sync).
      - Supports Room Listening Mode, Wake-Word Filter, Bilingual ID/EN auto-sync, Barge-In, and Secret Redaction.
    """

    name = "voice_engine"
    description = "Unified Voice-to-Voice conversation loop, room mode, TTS/STT settings, and spoken transcript log."
    commands = ("/voice",)

    def __init__(self, context: Dict[str, Any]) -> None:
        super().__init__(context)
        self.engine = None
        self.room_mode: bool = False
        self.wake_word_only: bool = False
        self.wake_word: str = "ultron"
        self.language: str = "auto"
        self.transcripts: List[Dict[str, Any]] = []

    def attach_engine(self, engine: Any) -> None:
        self.engine = engine

    def _ensure_engine(self) -> Any:
        if self.engine is None:
            from desktop_ui.voice_engine import UltronVoiceEngine
            self.engine = UltronVoiceEngine()
        return self.engine

    def health_check(self) -> Dict[str, Any]:
        eng = self.engine
        tts_ready = getattr(eng, "tts_available", False) if eng else False
        stt_ready = getattr(eng, "stt_available", False) if eng else False
        return {
            "module": self.name,
            "status": "OK",
            "detail": f"v2v_ready=True, room_mode={self.room_mode}, lang={self.language}, tts_hw={tts_ready}, stt_hw={stt_ready}",
        }

    def record_turn(self, speaker: str, text: str, lang: str = "auto") -> Dict[str, Any]:
        clean = self.guard.redact_secrets(text or "").strip()
        entry = {"speaker": speaker, "text": clean, "lang": lang, "ts": time.time()}
        self.transcripts.append(entry)
        if len(self.transcripts) > 100:
            self.transcripts = self.transcripts[-100:]
        return entry

    def shutdown(self) -> None:
        if self.engine is not None:
            try:
                self.engine.stop_voice_conversation()
            except Exception:
                pass

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        parts = shlex.split(args) if args.strip() else ["status"]
        sub = parts[0].lower()
        eng = self._ensure_engine()

        if sub in {"status", "info"}:
            return (
                f"[VoiceEngine // V2V] conversation_loop={eng.hands_free_loop}, room_mode={self.room_mode}, "
                f"wake_only={self.wake_word_only} ('{self.wake_word}'), lang={self.language}, "
                f"muted={eng.muted}, rate={eng.speech_rate}wpm, tts_hw={eng.tts_available}, stt_hw={eng.stt_available}, "
                f"turns={len(self.transcripts)}"
            )

        if sub in {"start", "on", "loop"}:
            router_cb = self.ctx.get("voice_turn_handler")
            eng.start_voice_conversation(
                turn_handler=router_cb,
                chat_id=chat_id,
                lang_hint="id-ID" if self.language == "id-ID" else "en-US",
                wake_word=self.wake_word if self.wake_word_only else None,
            )
            if not eng.hands_free_loop:
                return "[VoiceEngine // V2V] Unable to start conversation loop; speech recognition is unavailable."
            return "[VoiceEngine // V2V] Continuous Voice-to-Voice conversation loop STARTED (half-duplex)."

        if sub in {"stop", "off"}:
            eng.stop_voice_conversation()
            self.room_mode = False
            return "[VoiceEngine // V2V] Voice-to-Voice conversation loop STOPPED."

        if sub == "room":
            mode = parts[1].lower() if len(parts) > 1 else "status"
            if mode in {"on", "start", "enable"}:
                self.room_mode = True
                eng.room_mode = True
                return "[VoiceEngine // V2V] Room listening mode ON (secret redaction active)."
            if mode in {"off", "stop", "disable"}:
                self.room_mode = False
                eng.room_mode = False
                return "[VoiceEngine // V2V] Room listening mode OFF."
            return f"[VoiceEngine // V2V] Room mode is {'ON' if self.room_mode else 'OFF'}."

        if sub == "wake":
            mode = parts[1].lower() if len(parts) > 1 else "status"
            if mode in {"on", "enable"}:
                self.wake_word_only = True
                return f"[VoiceEngine // V2V] Wake-word filter ON ('{self.wake_word}')."
            if mode in {"off", "disable"}:
                self.wake_word_only = False
                return "[VoiceEngine // V2V] Wake-word filter OFF (direct continuous talk)."
            return f"[VoiceEngine // V2V] Wake-word filter is {'ON' if self.wake_word_only else 'OFF'}."

        if sub == "lang" and len(parts) >= 2:
            code = parts[1].lower()
            self.language = "id-ID" if code.startswith("id") else ("en-US" if code.startswith("en") else "auto")
            eng.default_lang = self.language
            return f"[VoiceEngine // V2V] Voice language set to {self.language}."

        if sub == "rate" and len(parts) >= 2:
            try:
                eng.speech_rate = max(110, min(240, int(parts[1])))
                return f"[VoiceEngine // V2V] Speech cadence set to {eng.speech_rate} wpm."
            except ValueError:
                return "[VoiceEngine // V2V] Usage: /voice rate <110..240>"

        if sub == "mute":
            eng.muted = True
            eng.stop_speaking()
            return "[VoiceEngine // V2V] Voice output MUTED."

        if sub == "unmute":
            eng.muted = False
            return "[VoiceEngine // V2V] Voice output UNMUTED."

        if sub == "say" and len(parts) >= 2:
            phrase = " ".join(parts[1:])
            spoken = eng.prepare_spoken_text(phrase)
            self.record_turn("ULTRON", spoken, lang)
            eng.speak(spoken, lang=lang)
            return f"[VoiceEngine // V2V] Spoken -> {spoken}"

        if sub == "talk" and len(parts) >= 2:
            spoken_in = " ".join(parts[1:])
            router_cb = self.ctx.get("voice_turn_handler")
            if not callable(router_cb):
                return "[VoiceEngine // V2V] Voice turn handler not bound."
            res = router_cb(chat_id, spoken_in, False)
            return f"[VoiceEngine // V2V Round-Trip]\nHeard  : {res['heard']}\nSpoken : {res['spoken_reply']}"

        if sub == "note" and len(parts) >= 2:
            rec = self.record_turn("ROOM", " ".join(parts[1:]), self.language)
            return f"[VoiceEngine // V2V] Room note recorded: {rec['text']}"

        if sub == "history":
            if not self.transcripts:
                return "[VoiceEngine // V2V] No voice transcripts yet."
            recent = self.transcripts[-6:]
            return "[VoiceEngine // V2V] Recent:\n" + "\n".join(f"  - [{t['speaker']}] {t['text']}" for t in recent)

        if sub == "clear":
            self.transcripts.clear()
            return "[VoiceEngine // V2V] Transcript buffer cleared."

        return (
            "[VoiceEngine // V2V] Usage: /voice status | start | stop | room <on|off> | wake <on|off> | "
            "lang <id|en|auto> | rate <wpm> | mute | unmute | say <text> | talk <text> | note <text> | history | clear"
        )


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return VoiceEngineModule(context)
