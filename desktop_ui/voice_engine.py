import math
import re
import threading
import time
import random
from typing import Callable, Optional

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
    Two-Way Desktop Voice Engine (STT + ULTRON-Cadence TTS + Real-Time Mouth Grid Lip-Sync).
    - Offline TTS via pyttsx3 / Windows SAPI5 tuned for deeper, colder, deliberate ULTRON pacing.
    - Drives 11-bar Mouth Grid amplitude callbacks in real time while speaking.
    - Supports staccato scoff/laugh mouth wave when ULTRON laughs condescendingly.
    - Supports Barge-In (instant interrupt when user hits mic or speaks).
    - Optional Speech-to-Text via SpeechRecognition (English + Indonesian).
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
        self.speech_rate: int = 162  # Deliberate, authoritative ULTRON cadence
        self.voice_volume: float = 0.95

        self._stop_speak_event = threading.Event()
        self._speak_lock = threading.Lock()
        self._active_tts_engine = None

    @staticmethod
    def _clean_for_speech(text: str) -> str:
        t = re.sub(r"```[\s\S]*?```", " Code block written to disk. ", text or "")
        t = re.sub(r"https?://\S+", " link displayed on screen ", t)
        t = re.sub(r"\[[A-Z0-9_ /:.-]+\]", "", t)
        t = re.sub(r"[*#`_~|]", " ", t)
        t = re.sub(r"\s+", " ", t).strip()
        return t[:650]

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

    def _animate_mouth_envelope(self, duration_est: float, scoff: bool) -> None:
        start = time.time()
        phase = 0.0
        while self.is_speaking and not self._stop_speak_event.is_set():
            elapsed = time.time() - start
            if elapsed > max(duration_est + 6.0, 25.0):
                break
            if scoff and elapsed < 0.75:
                # 3 sharp staccato scoff pulses ("Heh-heh-heh")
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
                # Prefer deep male English voices (David / George / Mark / Richard / Guy)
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
                    # Headless / no-TTS fallback still animates mouth cleanly for reading cadence
                    end_at = time.time() + min(duration_est, 4.0)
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

    def listen_once(self, lang_hint: str = "en-US") -> None:
        if self.is_listening:
            return
        # Barge-in: immediately interrupt ULTRON if currently speaking
        if self.is_speaking:
            self.stop_speaking()

        t = threading.Thread(target=self._listen_worker, args=(lang_hint,), daemon=True)
        t.start()

    def _listen_worker(self, lang_hint: str) -> None:
        if sr is None:
            if self.on_voice_error:
                self.on_voice_error("SpeechRecognition is not installed. Run install.bat/install.sh or use the text dock.")
            return

        self.is_listening = True
        if self.on_listen_state:
            self.on_listen_state(True)

        recognizer = sr.Recognizer()
        recognizer.pause_threshold = 0.85
        recognizer.energy_threshold = 280

        try:
            with sr.Microphone() as source:
                recognizer.adjust_for_ambient_noise(source, duration=0.35)
                audio = recognizer.listen(source, timeout=7, phrase_time_limit=14)
            text = None
            for code in [lang_hint, "id-ID" if lang_hint != "id-ID" else "en-US"]:
                try:
                    text = recognizer.recognize_google(audio, language=code)
                    if text:
                        break
                except Exception:
                    continue
            if text and self.on_transcript:
                self.on_transcript(text.strip())
            elif not text and self.on_voice_error:
                self.on_voice_error("Voice captured, but no clear speech recognized.")
        except Exception as exc:
            if self.on_voice_error:
                self.on_voice_error(f"Microphone notice: {exc}")
        finally:
            self.is_listening = False
            if self.on_listen_state:
                self.on_listen_state(False)
