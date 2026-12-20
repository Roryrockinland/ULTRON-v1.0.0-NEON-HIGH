"""
ULTRON v1.0.0 — Ultron Voice Signature Engine.

Goal: turn a generic system TTS voice into a recognisably *Ultron* voice —
low, cold, deliberate, with a faint synthetic resonance — using only the
Windows SAPI engine and the Python standard library (no numpy, no API key).

Pipeline:
    text ──SAPI──► WAV (22.05 kHz mono)
         ──DSP──► pitch shift down + formant tilt + slight metallic ring
                + deliberate inter-sentence pauses
         ──► play (winsound / PowerShell fallback)

The default pitch shift lowers frequency by 12% and lengthens the audio by
about 14%; punctuation cadence is left to the synthesizer.
"""

from __future__ import annotations

import math
import os
import re
import struct
import subprocess
import sys
import tempfile
import threading
import time
import wave
from pathlib import Path
from typing import List, Optional, Sequence, Tuple


# ---------------------------------------------------------------------------
# WAV I/O helpers
# ---------------------------------------------------------------------------

def _read_wav(path: str) -> Tuple[int, List[float]]:
    """Return (sample_rate, mono float samples in [-1, 1])."""
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        ch = w.getnchannels()
        sw = w.getsampwidth()
        raw = w.readframes(w.getnframes())
    if sw != 2:
        raise ValueError(f"expected 16-bit PCM, got {sw * 8}-bit")
    n = len(raw) // 2
    ints = struct.unpack(f"<{n}h", raw)
    if ch == 2:
        ints = tuple((ints[i] + ints[i + 1]) * 0.5 for i in range(0, len(ints), 2))
    return sr, [x / 32768.0 for x in ints]


def _write_wav(path: str, sr: int, samples: Sequence[float]) -> None:
    clamped = [max(-1.0, min(1.0, x)) for x in samples]
    data = struct.pack(f"<{len(clamped)}h", *(int(x * 32767.0) for x in clamped))
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(data)


# ---------------------------------------------------------------------------
# DSP primitives (pure Python, no numpy)
# ---------------------------------------------------------------------------

def _resample(samples: List[float], ratio: float) -> List[float]:
    """Linear-interpolation resampler. ratio > 1 = shorter/faster."""
    if ratio <= 0 or not samples:
        return []
    out_len = max(1, int(len(samples) / ratio))
    out: List[float] = []
    for i in range(out_len):
        src = i * ratio
        i0 = int(src)
        i1 = min(i0 + 1, len(samples) - 1)
        frac = src - i0
        out.append(samples[i0] * (1.0 - frac) + samples[i1] * frac)
    return out


def _one_pole_lowpass(samples: List[float], cutoff_hz: float, sr: int) -> List[float]:
    if cutoff_hz <= 0 or cutoff_hz >= sr * 0.5:
        return list(samples)
    a = math.exp(-2.0 * math.pi * cutoff_hz / sr)
    out = []
    prev = 0.0
    for x in samples:
        prev = (1.0 - a) * x + a * prev
        out.append(prev)
    return out


def _one_pole_highpass(samples: List[float], cutoff_hz: float, sr: int) -> List[float]:
    if cutoff_hz <= 0:
        return list(samples)
    a = math.exp(-2.0 * math.pi * cutoff_hz / sr)
    out = []
    prev_x = 0.0
    prev_y = 0.0
    for x in samples:
        y = a * (prev_y + x - prev_x)
        prev_x, prev_y = x, y
        out.append(y)
    return out


def _comb_resonance(samples: List[float], delay_ms: float, sr: int, mix: float) -> List[float]:
    """Short comb filter: gives the faint metallic / throaty ring of a machine voice."""
    d = max(1, int(sr * delay_ms / 1000.0))
    if d >= len(samples):
        return list(samples)
    out = list(samples)
    for i in range(d, len(samples)):
        out[i] = samples[i] + mix * out[i - d]
    return out


def _soft_clip(samples: List[float], drive: float = 1.0) -> List[float]:
    """tanh-shaped saturation: warms and thickens the low end."""
    return [math.tanh(x * drive) for x in samples]


def _normalise(samples: List[float], peak: float = 0.92) -> List[float]:
    mx = max((abs(x) for x in samples), default=0.0)
    if mx <= 1e-9:
        return list(samples)
    gain = peak / mx
    return [x * gain for x in samples]


def _detect_pitch(samples: List[float], sr: int) -> float:
    """
    Median autocorrelation pitch over voiced frames.

    Uses the *lowest* lag whose correlation is within 85% of the strongest
    peak. Plain argmax tends to lock onto a harmonic of a deep male voice,
    which makes a genuine pitch drop look like "no change".
    """
    frame, hop = 2048, 512
    lo, hi = int(sr / 400), int(sr / 60)
    found: List[float] = []
    for start in range(0, len(samples) - frame, hop):
        seg = samples[start:start + frame]
        energy = sum(x * x for x in seg) / frame
        if energy < 1e-4:
            continue
        mean = sum(seg) / frame
        seg = [x - mean for x in seg]
        upper = min(hi, frame - 1)
        corr: List[float] = [0.0] * (upper + 1)
        for lag in range(lo, upper + 1):
            num = 0.0
            for i in range(frame - lag):
                num += seg[i] * seg[i + lag]
            den = math.sqrt(
                sum(x * x for x in seg[: frame - lag])
                * sum(x * x for x in seg[lag:])
            )
            corr[lag] = num / den if den > 1e-9 else 0.0
        peak = max(corr[lo:upper + 1])
        if peak < 0.35:
            continue
        thresh = peak * 0.85
        lag = next((l for l in range(lo, upper + 1) if corr[l] >= thresh), None)
        if lag:
            found.append(sr / lag)
    found.sort()
    return found[len(found) // 2] if found else 0.0


# ---------------------------------------------------------------------------
# Voice signature
# ---------------------------------------------------------------------------

class UltronVoiceSignature:
    """Parameters defining how 'Ultron' the voice sounds."""

    # Faster and lighter than the earlier setup. `pitch_shift` near 1.0 keeps
    # the natural pitch (0.88 made everything sound slowed and heavy); the
    # remaining character comes from a mild comb and soft saturation, while the
    # low-pass is only just dark enough to stay synthetic.
    pitch_shift: float = 0.97
    formant_cut_hz: float = 9000.0  # keep consonants crisp / bright
    body_boost_hz: float = 150.0
    comb_delay_ms: float = 2.0      # subtle metallic resonance
    comb_mix: float = 0.06
    drive: float = 1.02
    sentence_pause_ms: int = 130
    clause_pause_ms: int = 55
    # Extra playback speedup applied when playing the DSP output, expressed as
    # a SOURCE rate multiple. Values > 1 play back faster (and slightly higher),
    # which is what makes the voice feel light instead of ponderous.
    playback_speed: float = 1.14

    def describe(self) -> dict:
        return {
            "pitch_shift": self.pitch_shift,
            "formant_cut_hz": self.formant_cut_hz,
            "body_boost_hz": self.body_boost_hz,
            "comb_delay_ms": self.comb_delay_ms,
            "comb_mix": self.comb_mix,
            "drive": self.drive,
            "sentence_pause_ms": self.sentence_pause_ms,
            "clause_pause_ms": self.clause_pause_ms,
            "playback_speed": self.playback_speed,
        }


def apply_ultron_dsp(samples: List[float], sr: int, sig: UltronVoiceSignature) -> Tuple[List[float], int]:
    """
    Apply the Ultron timbre to a mono float buffer.

    Returns (samples, sample_rate). The pitch drop is obtained by resampling
    the buffer *outward* (ratio < 1 => fewer samples are discarded per unit of
    time), which lowers pitch and lengthens the phrase. The returned rate is
    the source rate: the effect lives in the samples themselves, so the file
    plays back at its true, lowered pitch anywhere.
    """
    if not samples:
        return [], sr

    # 1. pitch shift. `_resample(ratio)` produces `len / ratio` samples and
    #    reads the source at `i * ratio`, so ratio < 1 duplicates information
    #    (longer buffer, lower fundamental) and ratio > 1 drops it (shorter,
    #    higher). The desired pitch multiplier is the resampling ratio. The drop
    #    lives inside the samples, so the file keeps its original rate and
    #    plays back at the correct pitch everywhere.
    if abs(sig.pitch_shift - 1.0) > 1e-3:
        stretched = _resample(samples, sig.pitch_shift)
    else:
        stretched = list(samples)

    # Remove rumble while retaining a little chest and intelligible consonants.
    clean = _one_pole_highpass(stretched, 70.0, sr)
    tilted = _one_pole_lowpass(clean, sig.formant_cut_hz, sr)
    body = _one_pole_lowpass(clean, sig.body_boost_hz, sr)
    tilted = [t + 0.12 * b for t, b in zip(tilted, body)]

    # Parallel comb resonance; the mix controls its audible strength directly.
    mixed = _comb_resonance(tilted, sig.comb_delay_ms, sr, sig.comb_mix)

    # 4. saturation + normalise
    shaped = _soft_clip(mixed, sig.drive)
    return _normalise(shaped, 0.92), sr


def _insert_pauses(samples: List[float], sr: int, sig: UltronVoiceSignature) -> List[float]:
    """Add deliberate silence after sentences so the cadence feels controlled."""
    out: List[float] = []
    sentence_gap = [0.0] * int(sr * sig.sentence_pause_ms / 1000.0)
    clause_gap = [0.0] * int(sr * sig.clause_pause_ms / 1000.0)
    # crude cadence: every ~1.9 s of audio gets a short clause beat,
    # every ~4.5 s gets a full sentence beat
    hop = int(sr * 0.05)
    since_sentence = 0.0
    since_clause = 0.0
    for i in range(0, len(samples), hop):
        chunk = samples[i:i + hop]
        out.extend(chunk)
        dur = len(chunk) / sr
        since_sentence += dur
        since_clause += dur
        if since_sentence >= 4.5:
            out.extend(sentence_gap)
            since_sentence = 0.0
            since_clause = 0.0
        elif since_clause >= 1.9:
            out.extend(clause_gap)
            since_clause = 0.0
    return out


# ---------------------------------------------------------------------------
# SAPI synthesis
# ---------------------------------------------------------------------------

def _sapi_to_wav(text: str, out_path: str, voice_hint: Optional[str] = None,
                 rate: int = -2) -> bool:
    """Render `text` to a 22.05 kHz mono WAV using Windows SAPI."""
    if sys.platform != "win32":
        return False
    try:
        import pythoncom
        import win32com.client
    except Exception:
        return False

    pythoncom.CoInitialize()
    try:
        voice = win32com.client.Dispatch("SAPI.SpVoice")
        if voice_hint:
            for v in voice.GetVoices():
                if voice_hint.lower() in v.GetDescription().lower():
                    voice.Voice = v
                    break
        voice.Rate = max(-10, min(10, rate))
        stream = win32com.client.Dispatch("SAPI.SpFileStream")
        stream.Open(out_path, 3, False)  # 3 = SSFMCreateForWrite
        voice.AudioOutputStream = stream
        voice.Speak(text)
        stream.Close()
        return True
    except Exception:
        return False
    finally:
        try:
            pythoncom.CoUninitialize()
        except Exception:
            pass


def play_wav(path: str, blocking: bool = True, stop_event: Optional[threading.Event] = None) -> None:
    """Play a WAV file, stopping early when `stop_event` is set."""
    if sys.platform == "win32":
        try:
            import winsound
            flags = winsound.SND_FILENAME | winsound.SND_NODEFAULT
            if blocking:
                winsound.PlaySound(path, flags)
                return
            winsound.PlaySound(path, flags | winsound.SND_ASYNC)
            if stop_event is not None:
                while not stop_event.wait(0.05):
                    pass
                winsound.PlaySound(None, winsound.SND_PURGE)
            return
        except Exception:
            pass
    # portable fallback
    try:
        if sys.platform == "darwin":
            cmd = ["afplay", path]
        else:
            cmd = ["aplay", "-q", path]
        proc = subprocess.Popen(cmd)
        if stop_event is not None:
            while proc.poll() is None:
                if stop_event.wait(0.05):
                    proc.terminate()
                    break
        else:
            proc.wait()
    except Exception:
        time.sleep(1.0)


# ---------------------------------------------------------------------------
# High level engine
# ---------------------------------------------------------------------------

class UltronVoiceEngine:
    """
    Text -> Ultron voice. Falls back cleanly to plain pyttsx3 when SAPI or
    the DSP path is unavailable, so the app always still speaks.

    Callbacks mirror the original engine so the HUD keeps working:
        on_speech_start / on_speech_end / on_mouth_level / on_listen_state /
        on_transcript / on_voice_error
    """

    def __init__(
        self,
        on_speech_start=None,
        on_speech_end=None,
        on_mouth_level=None,
        on_listen_state=None,
        on_transcript=None,
        on_voice_error=None,
        signature: Optional[UltronVoiceSignature] = None,
    ):
        self.on_speech_start = on_speech_start
        self.on_speech_end = on_speech_end
        self.on_mouth_level = on_mouth_level
        self.on_listen_state = on_listen_state
        self.on_transcript = on_transcript
        self.on_voice_error = on_voice_error

        self.muted = False
        self.is_speaking = False
        self.is_listening = False
        self.hands_free_loop = False
        self.room_mode = False
        # Push-to-talk records a fixed window with automatic gain instead of
        # waiting for the voice-activity detector. This is the reliable mode
        # for quiet or partially-blocked microphones.
        self.push_to_talk = False
        self.push_to_talk_seconds = 5.0
        self._last_raw_peak = 0
        self.default_lang = "auto"
        self.speech_rate = 188
        self.voice_volume = 0.95

        self.signature = signature or UltronVoiceSignature()
        self.voice_hint = os.getenv("ULTRON_TTS_VOICE", "David")
        self._stop_speak_event = threading.Event()
        self._stop_loop_event = threading.Event()
        self._speak_lock = threading.Lock()
        self._active_tts_engine = None
        self._loop_thread = None
        self._loop_lock = threading.Lock()
        self._turn_done = threading.Event()
        self._turn_done.set()
        self._last_wav: Optional[str] = None

        try:
            import pyttsx3  # noqa: F401
            self._pyttsx3 = __import__("pyttsx3")
        except ImportError:
            self._pyttsx3 = None
        try:
            import speech_recognition  # noqa: F401
            self._sr = __import__("speech_recognition")
        except ImportError:
            self._sr = None

    # ---------------------------------------------------------------- props
    @property
    def tts_available(self) -> bool:
        return self._pyttsx3 is not None or sys.platform == "win32"

    @property
    def stt_available(self) -> bool:
        if self._sr is None:
            return False
        # SpeechRecognition needs a capture backend. PyAudio is preferred, but
        # our sounddevice recorder works without it.
        try:
            import pyaudio  # noqa: F401
            return True
        except Exception:
            pass
        try:
            from desktop_ui.mic_capture import backend_available
            return backend_available()
        except Exception:
            return False

    @property
    def mic_available(self) -> bool:
        """True when a microphone device can actually be opened."""
        try:
            from desktop_ui.mic_capture import default_input_name
            return default_input_name() is not None
        except Exception:
            return False

    # ------------------------------------------------------------- text prep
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

    # -------------------------------------------------------------- control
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
        self._turn_done.set()
        self.stop_speaking()

    def complete_voice_turn(self) -> None:
        self._turn_done.set()

    def start_voice_conversation(self, turn_handler=None, chat_id="voice_main",
                                 lang_hint="id-ID", wake_word=None) -> None:
        with self._loop_lock:
            if self._loop_thread and self._loop_thread.is_alive():
                if not self.hands_free_loop and self.on_voice_error:
                    self.on_voice_error("Microphone is stopping; try starting hands-free again in a moment.")
                return
            if self._sr is None:
                self.hands_free_loop = False
                if self.on_voice_error:
                    self.on_voice_error("Voice-to-Voice unavailable: install SpeechRecognition and a microphone backend.")
                return
            self.hands_free_loop = True
            self._stop_loop_event.clear()
            self._turn_done.set()
            self._loop_thread = threading.Thread(
                target=self._conversation_loop_worker,
                args=(turn_handler, chat_id, lang_hint, wake_word),
                daemon=True,
            )
            self._loop_thread.start()

    def _conversation_loop_worker(self, turn_handler, chat_id, lang_hint, wake_word) -> None:
        while self.hands_free_loop and not self._stop_loop_event.is_set():
            if self.is_speaking:
                time.sleep(0.1)
                continue
            heard = self._capture_single_phrase(lang_hint=lang_hint)
            if not heard or self._stop_loop_event.is_set():
                self._stop_loop_event.wait(1.0)
                continue
            if self.is_speaking:
                continue
            if wake_word:
                if wake_word.lower() not in heard.lower():
                    continue
                heard = re.sub(re.escape(wake_word), "", heard, flags=re.IGNORECASE).strip(" ,:.")
                if not heard:
                    continue
            if self.on_transcript:
                self._turn_done.clear()
                self.on_transcript(heard)
                while not self._stop_loop_event.is_set() and not self._turn_done.wait(0.2):
                    pass
                self._stop_loop_event.wait(0.5)
            elif callable(turn_handler):
                res = turn_handler(chat_id, heard, False)
                spoken = res.get("spoken_reply", "") if isinstance(res, dict) else str(res)
                lang = res.get("lang", "en") if isinstance(res, dict) else "en"
                scoff = bool(res.get("scoff", False)) if isinstance(res, dict) else False
                if spoken and not self.muted:
                    self._speak_sync(self.prepare_spoken_text(spoken), lang=lang, scoff=scoff)

    # -------------------------------------------------------------- speaking
    def speak(self, text: str, lang: str = "en", scoff: bool = False, on_complete=None) -> None:
        if self.muted or not text:
            if on_complete:
                on_complete()
            return
        self.stop_speaking()
        self._stop_speak_event.clear()
        clean = self._clean_for_speech(text)
        if not clean:
            if on_complete:
                on_complete()
            return
        threading.Thread(
            target=self._speak_worker, args=(clean, lang, scoff, on_complete), daemon=True
        ).start()

    def _speak_sync(self, clean_text: str, lang: str = "en", scoff: bool = False) -> None:
        self._stop_speak_event.clear()
        self._speak_worker(clean_text, lang, scoff, None)

    def _animate_mouth_envelope(self, duration_est: float, scoff: bool) -> None:
        start = time.time()
        phase = 0.0
        try:
            while self.is_speaking and not self._stop_speak_event.is_set():
                elapsed = time.time() - start
                if elapsed > max(duration_est + 6.0, 25.0):
                    break
                if scoff and elapsed < 0.75:
                    burst = abs(math.sin(elapsed * 22.0))
                    level = 0.92 if burst > 0.45 else 0.12
                else:
                    phase += 0.34
                    syllable = 0.52 + 0.35 * math.sin(phase) + 0.18 * math.sin(phase * 2.3 + 0.2)
                    level = max(0.08, min(1.0, syllable))
                if self.on_mouth_level:
                    self.on_mouth_level(level, scoff)
                time.sleep(0.035)
        except Exception:
            # This runs on a daemon thread that the interpreter kills during
            # shutdown. Any error here is cosmetic (the face stops animating),
            # and an unhandled one prints a bare "Exception in thread" banner
            # with no traceback, which reads like a crash during exit.
            pass
        try:
            if self.on_mouth_level:
                self.on_mouth_level(0.0, False)
        except Exception:
            pass

    def render_to_wav(self, text: str, out_path: Optional[str] = None) -> Optional[str]:
        """Synthesize `text` with the Ultron timbre and return the WAV path."""
        out_path = out_path or str(
            Path(tempfile.gettempdir()) / f"ultron_voice_{int(time.time() * 1000)}.wav"
        )
        raw_path = out_path + ".raw.wav"
        # SAPI rate 0 is its normal speed; the old -2 was a deliberate slowdown
        # that made every reply drag. Speed now comes from SAPI plus the DSP
        # playback_speed multiplier below.
        if not _sapi_to_wav(text, raw_path, voice_hint=self.voice_hint, rate=1):
            return None
        try:
            sr, samples = _read_wav(raw_path)
            processed, play_rate = apply_ultron_dsp(samples, sr, self.signature)
            if self._stop_speak_event.is_set():
                return None
            # Play the buffer back a little faster: raising the sample rate a
            # player sees shortens the phrase, which is the "light" feel.
            play_rate = int(play_rate * max(0.5, min(2.0, self.signature.playback_speed)))
            # Write the buffer at the *raised* rate so the file truly has fewer
            # samples per second: every player then reads it as faster speech,
            # instead of only our own player doing so (winsound ignores hints).
            _write_wav(out_path, play_rate, processed)
            return out_path
        finally:
            try:
                os.unlink(raw_path)
            except OSError:
                pass

    def _speak_worker(self, clean_text: str, lang: str, scoff: bool, on_complete=None) -> None:
        with self._speak_lock:
            self.is_speaking = True
            if self.on_speech_start:
                self.on_speech_start()

            words = max(1, len(clean_text.split()))
            duration_est = words / 2.6
            threading.Thread(
                target=self._animate_mouth_envelope, args=(duration_est, scoff), daemon=True
            ).start()

            wav_path = None
            try:
                wav_path = self.render_to_wav(clean_text)
                if wav_path and not self._stop_speak_event.is_set():
                    self._last_wav = wav_path
                    play_wav(wav_path, blocking=True, stop_event=self._stop_speak_event)
                elif self._pyttsx3 is not None:
                    self._speak_pyttsx3_fallback(clean_text, scoff)
                else:
                    end_at = time.time() + min(duration_est, 1.2)
                    while time.time() < end_at and not self._stop_speak_event.is_set():
                        time.sleep(0.05)
            except Exception as exc:
                if self.on_voice_error:
                    self.on_voice_error(f"Voice notice: {exc}")
            finally:
                self.is_speaking = False
                self._active_tts_engine = None
                if self.on_mouth_level:
                    self.on_mouth_level(0.0, False)
                if wav_path:
                    try:
                        os.unlink(wav_path)
                    except OSError:
                        pass
                if self.on_speech_end:
                    self.on_speech_end()
                if on_complete:
                    on_complete()

    def _speak_pyttsx3_fallback(self, clean_text: str, scoff: bool) -> None:
        engine = self._pyttsx3.init()
        self._active_tts_engine = engine
        try:
            voices = engine.getProperty("voices") or []
            for v in voices:
                desc = (getattr(v, "name", "") + " " + getattr(v, "id", "")).lower()
                if any(k in desc for k in ("david", "george", "mark", "richard", "male")):
                    engine.setProperty("voice", v.id)
                    break
            engine.setProperty("rate", self.speech_rate - (12 if scoff else 0))
            engine.setProperty("volume", self.voice_volume)
            engine.say(clean_text)
            engine.runAndWait()
        finally:
            self._active_tts_engine = None

    # ----------------------------------------------------------------- STT
    def _recognize_with(self, recognizer, audio, lang_hint: str) -> Optional[str]:
        """Run Google STT for the hinted language, then the other one."""
        order = [lang_hint]
        if lang_hint in {"id-ID", "id"}:
            order.append("en-US")
        elif lang_hint in {"en-US", "en"}:
            order.append("id-ID")
        for code in order:
            try:
                text = recognizer.recognize_google(audio, language=code)
                if text and text.strip():
                    return text.strip()
            except Exception:
                continue
        return None

    def _capture_single_phrase(self, lang_hint: str = "id-ID") -> Optional[str]:
        sr_mod = self._sr
        if sr_mod is None:
            if self.on_voice_error:
                self.on_voice_error(
                    "SpeechRecognition is not installed. Run install.bat/install.sh or use the text dock."
                )
            return None

        self.is_listening = True
        if self.on_listen_state:
            self.on_listen_state(True)
        recognizer = sr_mod.Recognizer()
        recognizer.pause_threshold = 0.85
        recognizer.energy_threshold = 280
        recognizer.dynamic_energy_threshold = True

        try:
            # ---------------------------------------------------------------
            # Path A: SpeechRecognition's own Microphone (needs PyAudio).
            # ---------------------------------------------------------------
            pyaudio_ok = True
            try:
                import pyaudio  # noqa: F401
            except Exception:
                pyaudio_ok = False

            if pyaudio_ok:
                try:
                    with sr_mod.Microphone() as source:
                        recognizer.adjust_for_ambient_noise(source, duration=0.30)
                        audio = recognizer.listen(source, timeout=7, phrase_time_limit=14)
                    return self._recognize_with(recognizer, audio, lang_hint)
                except sr_mod.WaitTimeoutError:
                    return None
                except Exception as exc:
                    # Fall through to the sounddevice backend rather than
                    # giving up: PyAudio may fail for device reasons.
                    if self.on_voice_error:
                        self.on_voice_error(f"PyAudio notice ({exc}); switching capture backend.")

            # ---------------------------------------------------------------
            # Path B: our own sounddevice recorder -> WAV -> AudioFile.
            # ---------------------------------------------------------------
            from desktop_ui.mic_capture import SoundDeviceRecorder, MicrophoneUnavailable

            path = str(
                Path(tempfile.gettempdir()) / f"ultron_mic_{int(time.time() * 1000)}.wav"
            )
            try:
                recorder = SoundDeviceRecorder(sample_rate=16000, channels=1)
            except MicrophoneUnavailable as exc:
                if self.on_voice_error:
                    self.on_voice_error(str(exc))
                return None

            ok, reason = recorder.record_phrase(
                path,
                timeout=8.0,
                phrase_limit=15.0,
                stop_event=self._stop_loop_event if self.hands_free_loop else self._stop_speak_event,
                on_level=lambda lvl: self.on_mouth_level(lvl, False) if self.on_mouth_level else None,
                push_to_talk=self.push_to_talk,
            )
            try:
                if not ok:
                    if self.on_voice_error and not (self.hands_free_loop and reason == "timeout"):
                        if reason == "timeout":
                            self.on_voice_error(
                                "Microphone is live but heard nothing. Check the input device and speak after the mic opens."
                            )
                        elif reason == "silent":
                            self.on_voice_error(
                                "The microphone is delivering no sound at all. "
                                "Enable it in Windows Settings > Privacy & security > Microphone, "
                                "and check that 'Let desktop apps access your microphone' is ON."
                            )
                        elif reason == "no_speech":
                            self.on_voice_error("Heard only noise; please speak a little louder.")
                    return None
                with sr_mod.AudioFile(path) as source:
                    audio = recognizer.record(source)
                self._last_raw_peak = getattr(recorder, "_last_raw_peak", 0)
                text = self._recognize_with(recognizer, audio, lang_hint)
                if not text and self.on_voice_error:
                    # Distinguish "no sound recorded" from "sound but no words".
                    # The clip has already been gain-normalised, so judge the
                    # ORIGINAL level: a microphone that peaked at 0.15% of full
                    # scale is silent no matter how much we amplified it.
                    raw_peak = self._last_raw_peak
                    if raw_peak < 800:
                        self.on_voice_error(
                            "The recording is effectively silent "
                            f"(raw peak {raw_peak / 327.67:.2f}% of full scale): the "
                            "microphone sends no usable audio. Enable it in Windows "
                            "Settings > Privacy & security > Microphone and turn on "
                            "'Let desktop apps access your microphone'."
                        )
                    else:
                        self.on_voice_error(
                            "Speech was captured but could not be transcribed. "
                            "Check the internet connection (Google STT needs a network)."
                        )
                return text
            finally:
                try:
                    os.unlink(path)
                except OSError:
                    pass
        except Exception as exc:
            if self.on_voice_error:
                self.on_voice_error(f"Microphone notice: {exc}")
        finally:
            self.is_listening = False
            if self.on_listen_state:
                self.on_listen_state(False)
        return None

    def listen_once(self, lang_hint: str = "id-ID") -> None:
        if self.is_listening or self.hands_free_loop:
            return
        if self.is_speaking:
            self.stop_speaking()
        threading.Thread(target=self._listen_worker, args=(lang_hint,), daemon=True).start()

    def _listen_worker(self, lang_hint: str) -> None:
        if self._sr is None:
            if self.on_voice_error:
                self.on_voice_error(
                    "SpeechRecognition is not installed. Run install.bat/install.sh or use the text dock."
                )
            return
        text = self._capture_single_phrase(lang_hint=lang_hint)
        if text and self.on_transcript:
            self.on_transcript(text)
        # No generic "nothing recognized" message here: _capture_single_phrase
        # already reports the precise reason (silent mic, no speech, or a
        # network failure), and a second vague message only obscures it.
