from __future__ import annotations

import math
import random
import re
import threading
import time
from typing import Any, Callable, Optional

try:
    import pyttsx3
except ImportError:
    pyttsx3 = None

try:
    import speech_recognition as sr
except ImportError:
    sr = None


class UltronVoiceEngine:
    """
    Unified Two-Way Voice-to-Voice Engine (STT + ULTRON-Cadence TTS + 11-Bar Mouth Lip-Sync).
    Voice settings remain UNLOCKED so you can freely adjust rate, language, and TTS backend.
    """

    def __init__(
        self,
        on_speech_start: Optional[Callable[[], None]] = None,
        on_speech_end: Optional[Callable[[], None]] = None,
        on_mouth_level: Optional[Callable[[float, bool], None]] = None,
        on_listen_state: Optional[Callable[[bool], None]] = None,
        on_transcript: Optional[Callable[[str], None]] = None,
        on_voice_error: Optional[Callable[[str], None]] = None,
    ):
        self.on_speech_start = on_speech_start
        self.on_speech_end = on_speech_end
        self.on_mouth_level = on_mouth_level
        self.on_listen_state = on_listen_state
        self.on_transcript = on_transcript
        self.on_voice_error = on_voice_error

        self.muted: bool = False
        self.is_speaking: bool = False
        self.is_listening: bool = False
        self.hands_free_loop: bool = False
        self.room_mode: bool = False
        self.default_lang: str = "auto"
        self.speech_rate: int = 162
        self.voice_volume: float = 0.95

        self._stop_speak_event = threading.Event()
        self._stop_loop_event = threading.Event()
        self._speak_lock = threading.Lock()
        self._active_tts_engine = None
        self._loop_thread: Optional[threading.Thread] = None

    @property
    def tts_available(self) -> bool:
        return pyttsx3 is not None

    @property
    def stt_available(self) -> bool:
        return sr is not None

    @staticmethod
    def _clean_for_speech(text: str) -> str:
        t = re.sub(r"```[\s\S]*?```", " Code block written to disk. ", text or "")
        t = re.sub(r"https?://\S+", " link displayed on screen ", t)
        t = re.sub(r"\[[A-Z0-9_ /:.+-]+\]", "", t)
        t = re.sub(r"[*#`_~|>]", " ", t)
        t = re.sub(r"\s+", " ", t).strip()
        return t[:650]

    @classmethod
    def prepare_spoken_text(cls, text: str) -> str:
        cleaned = cls._clean_for_speech(text)
        return cleaned or "Command completed."

    def stop_speaking(self) -> None:
        self._stop_speak_event.set()
        eng = self._active_tts_engine
        if eng is not None:
            try:
                eng.stop()
            except Exception:
                pass
        self.is_speaking = False
        if self.on_mouth_level:
            self.on_mouth_level(0.0, False)

    def stop_voice_conversation(self) -> None:
        self.hands_free_loop = False
        self._stop_loop_event.set()
        self.stop_speaking()

    def start_voice_conversation(
        self,
        turn_handler: Optional[Callable[[str, str, bool], Any]] = None,
        chat_id: str = "voice_main",
        lang_hint: str = "id-ID",
        wake_word: Optional[str] = None,
    ) -> None:
        self.hands_free_loop = True
        self._stop_loop_event.clear()
        if sr is None:
            if self.on_voice_error:
                self.on_voice_error("Voice-to-Voice active in standby (install SpeechRecognition + PyAudio for live mic).")
            return
        if self._loop_thread and self._loop_thread.is_alive():
            return
        self._loop_thread = threading.Thread(
            target=self._conversation_loop_worker,
            args=(turn_handler, chat_id, lang_hint, wake_word),
            daemon=True,
        )
        self._loop_thread.start()

    def _conversation_loop_worker(
        self,
        turn_handler: Optional[Callable[[str, str, bool], Any]],
        chat_id: str,
        lang_hint: str,
        wake_word: Optional[str],
    ) -> None:
        while self.hands_free_loop and not self._stop_loop_event.is_set():
            if self.is_speaking:
                time.sleep(0.1)
                continue
            heard = self._capture_single_phrase(lang_hint=lang_hint)
            if not heard or self._stop_loop_event.is_set():
                time.sleep(0.15)
                continue
            if wake_word:
                if wake_word.lower() not in heard.lower():
                    continue
                heard = re.sub(re.escape(wake_word), "", heard, flags=re.IGNORECASE).strip(" ,:.")
                if not heard:
                    continue
            if self.on_transcript:
                self.on_transcript(heard)
            elif callable(turn_handler):
                res = turn_handler(chat_id, heard, False)
                spoken = res.get("spoken_reply", "") if isinstance(res, dict) else str(res)
                reply_lang = res.get("lang", "en") if isinstance(res, dict) else "en"
                scoff = bool(res.get("scoff", False)) if isinstance(res, dict) else False
                if spoken and not self.muted:
                    self._speak_sync(self.prepare_spoken_text(spoken), lang=reply_lang, scoff=scoff)

    def speak(self, text: str, lang: str = "en", scoff: bool = False, on_complete: Optional[Callable[[], None]] = None) -> None:
        if self.muted or not text:
            if on_complete:
                on_complete()
            return
        self.stop_speaking()
        self._stop_speak_event.clear()
        clean_text = self._clean_for_speech(text)
        if not clean_text:
            if on_complete:
                on_complete()
            return

        t = threading.Thread(
            target=self._speak_worker,
            args=(clean_text, lang, scoff, on_complete),
            daemon=True,
        )
        t.start()

    def _speak_sync(self, clean_text: str, lang: str = "en", scoff: bool = False) -> None:
        self._stop_speak_event.clear()
        self._speak_worker(clean_text, lang, scoff, None)

    def _animate_mouth_envelope(self, duration_est: float, scoff: bool) -> None:
        start = time.time()
        phase = 0.0
        while self.is_speaking and not self._stop_speak_event.is_set():
            elapsed = time.time() - start
            if elapsed > max(duration_est + 6.0, 25.0):
                break
            if scoff and elapsed < 0.75:
                burst = abs(math.sin(elapsed * 22.0))
                level = 0.92 if burst > 0.45 else 0.12
            else:
                phase += 0.34
                syllable = 0.52 + 0.35 * math.sin(phase) + 0.18 * math.sin(phase * 2.3 + random.uniform(-0.3, 0.3))
                level = max(0.08, min(1.0, syllable))
            if self.on_mouth_level:
                self.on_mouth_level(level, scoff)
            time.sleep(0.035)
        if self.on_mouth_level:
            self.on_mouth_level(0.0, False)

    def _select_ultron_voice(self, engine, lang: str) -> None:
        try:
            voices = engine.getProperty("voices") or []
            preferred = None
            if lang == "id":
                for v in voices:
                    name_low = (getattr(v, "name", "") + " " + getattr(v, "id", "")).lower()
                    if any(k in name_low for k in ["andika", "indonesian", "id_id", "id-id"]):
                        preferred = v.id
                        break
            if not preferred:
                for v in voices:
                    name_low = (getattr(v, "name", "") + " " + getattr(v, "id", "")).lower()
                    if any(k in name_low for k in ["david", "george", "mark", "richard", "guy", "male", "en-us"]):
                        preferred = v.id
                        break
            if preferred:
                engine.setProperty("voice", preferred)
        except Exception:
            pass

    def _speak_worker(self, clean_text: str, lang: str, scoff: bool, on_complete: Optional[Callable[[], None]]) -> None:
        with self._speak_lock:
            self.is_speaking = True
            if self.on_speech_start:
                self.on_speech_start()

            words = max(1, len(clean_text.split()))
            duration_est = words / 2.6
            anim_thread = threading.Thread(target=self._animate_mouth_envelope, args=(duration_est, scoff), daemon=True)
            anim_thread.start()

            try:
                if pyttsx3 is not None:
                    engine = pyttsx3.init()
                    self._active_tts_engine = engine
                    self._select_ultron_voice(engine, lang)
                    engine.setProperty("rate", self.speech_rate - (10 if scoff else 0))
                    engine.setProperty("volume", self.voice_volume)
                    engine.say(clean_text)
                    engine.runAndWait()
                    self._active_tts_engine = None
                else:
                    end_at = time.time() + min(duration_est, 1.2)
                    while time.time() < end_at and not self._stop_speak_event.is_set():
                        time.sleep(0.05)
            except Exception as exc:
                if self.on_voice_error:
                    self.on_voice_error(f"TTS notice: {exc}")
            finally:
                self.is_speaking = False
                self._active_tts_engine = None
                if self.on_mouth_level:
                    self.on_mouth_level(0.0, False)
                if self.on_speech_end:
                    self.on_speech_end()
                if on_complete:
                    on_complete()

    def _capture_single_phrase(self, lang_hint: str = "id-ID") -> Optional[str]:
        if sr is None:
            return None
        self.is_listening = True
        if self.on_listen_state:
            self.on_listen_state(True)

        recognizer = sr.Recognizer()
        recognizer.pause_threshold = 0.85
        recognizer.energy_threshold = 280
        recognizer.dynamic_energy_threshold = True

        try:
            with sr.Microphone() as source:
                recognizer.adjust_for_ambient_noise(source, duration=0.30)
                audio = recognizer.listen(source, timeout=7, phrase_time_limit=14)
            codes = [lang_hint, "en-US" if lang_hint == "id-ID" else "id-ID"]
            for code in codes:
                try:
                    text = recognizer.recognize_google(audio, language=code)
                    if text:
                        return text.strip()
                except Exception:
                    continue
        except Exception as exc:
            if self.on_voice_error:
                self.on_voice_error(f"Microphone notice: {exc}")
        finally:
            self.is_listening = False
            if self.on_listen_state:
                self.on_listen_state(False)
        return None

    def listen_once(self, lang_hint: str = "id-ID") -> None:
        if self.is_listening:
            return
        if self.is_speaking:
            self.stop_speaking()
        t = threading.Thread(target=self._listen_worker, args=(lang_hint,), daemon=True)
        t.start()

    def _listen_worker(self, lang_hint: str) -> None:
        if sr is None:
            if self.on_voice_error:
                self.on_voice_error("SpeechRecognition is not installed. Run install.bat/install.sh or use the text dock.")
            return
        text = self._capture_single_phrase(lang_hint=lang_hint)
        if text and self.on_transcript:
            self.on_transcript(text)
        elif not text and self.on_voice_error:
            self.on_voice_error("Voice captured, but no clear speech recognized.")
