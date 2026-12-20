"""
Microphone capture backend for ULTRON, built on `sounddevice`.

Why this exists: `speech_recognition.Microphone` requires PyAudio. On this
machine PyAudio has no prebuilt wheel for Python 3.15 and fails to compile, so
every `sr.Microphone()` call raised and the app silently heard nothing. This
module records through `sounddevice`/PortAudio instead (which installs cleanly),
writes a standard 16-bit mono WAV, and hands the path to SpeechRecognition's
`AudioFile`, so the rest of the recogniser pipeline is unchanged.

The recorder also does its own voice-activity detection: it waits for speech to
exceed a noise floor, and stops after a period of silence, so the user does not
have to time their sentence.
"""

from __future__ import annotations

import struct
import threading
import time
import wave
from pathlib import Path
from typing import List, Optional, Tuple


class MicrophoneUnavailable(RuntimeError):
    """Raised when no usable input device / backend can be opened."""


def backend_available() -> bool:
    try:
        import sounddevice  # noqa: F401
    except Exception:
        return False
    return True


def list_input_devices() -> List[dict]:
    """Return input-capable devices as [{index, name, channels, rate}]."""
    try:
        import sounddevice as sd
    except Exception:
        return []
    out: List[dict] = []
    try:
        for idx, dev in enumerate(sd.query_devices()):
            if dev.get("max_input_channels", 0) > 0:
                out.append({
                    "index": idx,
                    "name": dev.get("name", f"device {idx}"),
                    "channels": int(dev.get("max_input_channels", 1)),
                    "rate": int(dev.get("default_samplerate", 44100)),
                })
    except Exception:
        return []
    return out


def default_input_name() -> Optional[str]:
    try:
        import sounddevice as sd
        return sd.query_devices(kind="input").get("name")
    except Exception:
        return None


class SoundDeviceRecorder:
    """
    Record one spoken phrase to a WAV file using voice-activity detection.

    Parameters
    ----------
    sample_rate:
        Capture rate. 16000 is what the Google recogniser expects; PortAudio
        resamples from the device's native rate automatically.
    """

    def __init__(
        self,
        sample_rate: int = 16000,
        channels: int = 1,
        block_ms: int = 30,
    ) -> None:
        if not backend_available():
            raise MicrophoneUnavailable(
                "The microphone backend is missing. Install it with: "
                "pip install sounddevice"
            )
        self.sample_rate = sample_rate
        self.channels = channels
        self.frame = max(1, int(sample_rate * block_ms / 1000))
        # Peak of the most recent recording BEFORE automatic gain was applied.
        # Callers use this to tell "quiet but real" from "physically silent".
        self._last_raw_peak = 0

    # ------------------------------------------------------------------ core
    @staticmethod
    def _rms(block: bytes) -> float:
        n = len(block) // 2
        if n == 0:
            return 0.0
        vals = struct.unpack(f"<{n}h", block)
        return (sum(v * v for v in vals) / n) ** 0.5

    def record_phrase(
        self,
        out_path: str,
        timeout: float = 8.0,
        phrase_limit: float = 15.0,
        silence_hold: float = 0.9,
        min_speech: float = 0.25,
        calibrate: float = 0.35,
        stop_event: Optional[threading.Event] = None,
        on_level=None,
        push_to_talk: bool = False,
    ) -> Tuple[bool, str]:
        """
        Record until speech starts and then stops. Returns (ok, reason).

        push_to_talk=True records for `phrase_limit` seconds regardless of
        level and applies automatic gain, which is the only workable mode when
        the microphone is very quiet (a blocked or low-gain device). Without
        it, a dead microphone can never trigger the voice-activity detector.
        """
        import sounddevice as sd
        import math

        try:
            device = sd.query_devices(kind="input")
        except Exception as exc:
            raise MicrophoneUnavailable(f"No input device available: {exc}") from exc

        # Always use the device's native rate for capture; request the target
        # rate only if supported, otherwise let PortAudio convert.
        native_rate = int(device.get("default_samplerate", 44100) or 44100)
        try:
            sd.check_input_settings(
                device=None, channels=self.channels, samplerate=self.sample_rate, dtype="int16"
            )
            capture_rate = self.sample_rate
        except Exception:
            capture_rate = native_rate
        self.frame = max(1, int(capture_rate * 0.03))

        frames: List[bytes] = []
        speech_started = False
        voiced_ms = 0.0
        silence_ms = 0.0
        started_at = time.time()

        try:
            stream = sd.RawInputStream(
                samplerate=capture_rate,
                blocksize=self.frame,
                channels=self.channels,
                dtype="int16",
            )
            stream.start()
        except Exception as exc:
            raise MicrophoneUnavailable(f"Cannot open the microphone: {exc}") from exc

        try:
            if push_to_talk:
                return self._record_fixed(
                    stream, out_path, capture_rate, phrase_limit, stop_event, on_level
                )

            # --- calibrate the noise floor from ambient sound
            floor_samples: List[float] = []
            cal_deadline = time.time() + max(0.1, calibrate)
            while time.time() < cal_deadline:
                if stop_event is not None and stop_event.is_set():
                    return False, "cancelled"
                block, _ = stream.read(self.frame)
                floor_samples.append(self._rms(bytes(block)))
            floor_samples.sort()
            ambient = floor_samples[len(floor_samples) // 2] if floor_samples else 0.0
            # Threshold: clearly above ambient, but never so high that quiet
            # speech is missed. 420 RMS ~ soft speech on a laptop mic.
            threshold = max(ambient * 2.6 + 180.0, 320.0)

            # --- listen for the start of speech
            while not speech_started:
                if stop_event is not None and stop_event.is_set():
                    return False, "cancelled"
                if time.time() - started_at > timeout:
                    return False, "timeout"
                block, _ = stream.read(self.frame)
                data = bytes(block)
                level = self._rms(data)
                if on_level is not None:
                    on_level(min(1.0, level / 6000.0))
                if level >= threshold:
                    speech_started = True
                    voiced_ms += 30.0
                    frames.append(data)

            # --- capture until the speaker pauses
            speech_started_at = time.time()
            while True:
                if stop_event is not None and stop_event.is_set():
                    return False, "cancelled"
                if time.time() - speech_started_at > phrase_limit:
                    break
                block, _ = stream.read(self.frame)
                data = bytes(block)
                level = self._rms(data)
                if on_level is not None:
                    on_level(min(1.0, level / 6000.0))
                frames.append(data)
                if level >= threshold:
                    voiced_ms += 30.0
                    silence_ms = 0.0
                else:
                    silence_ms += 30.0
                    if silence_ms >= silence_hold * 1000.0:
                        break
        finally:
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass
            if on_level is not None:
                on_level(0.0)

        if voiced_ms < min_speech * 1000.0:
            return False, "no_speech"

        # Trim the trailing silence so the recogniser gets a tight clip.
        keep_blocks = len(frames) - int(silence_ms / 30.0) + int(0.25 * 33)
        if keep_blocks >= 2:
            frames = frames[:keep_blocks]

        self._write_wav(out_path, capture_rate, frames)
        return True, "ok"

    def _record_fixed(
        self,
        stream,
        out_path: str,
        capture_rate: int,
        seconds: float,
        stop_event: Optional[threading.Event],
        on_level,
    ) -> Tuple[bool, str]:
        """Record a fixed window with automatic gain (push-to-talk mode)."""
        import math

        frames: List[bytes] = []
        peak = 0
        deadline = time.time() + seconds
        while time.time() < deadline:
            if stop_event is not None and stop_event.is_set():
                return False, "cancelled"
            block, _ = stream.read(self.frame)
            data = bytes(block)
            frames.append(data)
            level = self._rms(data)
            peak = max(peak, int(level * 1.414))
            if on_level is not None:
                # Scale the on-screen meter against a quiet-mic expectation.
                on_level(min(1.0, level / 900.0))

        if not frames:
            return False, "no_speech"

        self._last_raw_peak = peak
        frames = self._apply_gain(frames, capture_rate, target_peak=9000)
        self._write_wav(out_path, capture_rate, frames)
        return True, "ok" if peak >= 3 else "silent"

    @staticmethod
    def _apply_gain(frames: List[bytes], capture_rate: int, target_peak: int = 9000) -> List[bytes]:
        """
        Normalise the clip so a very quiet microphone is still intelligible.

        Gain is capped at +34 dB to avoid amplifying pure noise into a roar
        when the device is completely dead.
        """
        import math

        values: List[int] = []
        for f in frames:
            values.extend(struct.unpack(f"<{len(f) // 2}h", f))
        if not values:
            return frames
        peak = max(abs(v) for v in values)
        if peak == 0:
            return frames
        gain = target_peak / peak
        gain = min(gain, 10 ** (34 / 20.0))
        if gain <= 1.05:
            return frames
        scaled = [max(-32768, min(32767, int(v * gain))) for v in values]
        return [struct.pack(f"<{len(scaled)}h", *scaled)]

    def _write_wav(self, path: str, rate: int, frames: List[bytes]) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        payload = b"".join(frames)
        with wave.open(path, "wb") as w:
            w.setnchannels(self.channels)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(payload)


def record_to_wav(**kwargs) -> Tuple[bool, str]:
    """Convenience wrapper around SoundDeviceRecorder.record_phrase."""
    out_path = kwargs.pop("out_path")
    recorder = SoundDeviceRecorder(
        sample_rate=kwargs.pop("sample_rate", 16000),
        channels=kwargs.pop("channels", 1),
    )
    return recorder.record_phrase(out_path, **kwargs)
