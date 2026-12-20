"""
Diagnose the microphone end-to-end: device -> permission -> signal -> STT.

Run this when Ultron "hears nothing". It reports exactly which link in the
chain is broken instead of failing silently.

    python tools/diagnose_mic.py            # full diagnosis
    python tools/diagnose_mic.py --boost    # same, but with +30 dB software gain
"""

from __future__ import annotations

import struct
import sys
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def section(title: str) -> None:
    print()
    print(f"--- {title} " + "-" * max(0, 58 - len(title)))


def check_backend() -> bool:
    section("1. capture backend")
    try:
        import sounddevice as sd
        print(f"sounddevice {sd.__version__}: OK")
    except Exception as exc:
        print(f"sounddevice MISSING ({exc}) -> pip install sounddevice")
        return False
    try:
        import pyaudio  # noqa: F401
        print("pyaudio      : present")
    except Exception:
        print("pyaudio      : absent (fine, sounddevice is used instead)")
    return True


def check_devices() -> int | None:
    section("2. input devices")
    import sounddevice as sd

    inputs = [(i, d) for i, d in enumerate(sd.query_devices())
              if d.get("max_input_channels", 0) > 0]
    for idx, d in inputs:
        print(f"  [{idx:3}] {d['name'][:46]:46} ch={d['max_input_channels']}")
    try:
        default = sd.query_devices(kind="input")
        print(f"\ndefault    : {default['name']}")
        return None
    except Exception as exc:
        print(f"\ndefault    : NONE ({exc})")
        return -1


def check_permission() -> None:
    section("3. Windows microphone permission")
    try:
        import winreg
        base = r"SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone"
        for hive, label in ((winreg.HKEY_CURRENT_USER, "HKCU"), (winreg.HKEY_LOCAL_MACHINE, "HKLM")):
            try:
                with winreg.OpenKey(hive, base) as k:
                    val, _ = winreg.QueryValueEx(k, "Value")
                    print(f"{label} global consent : {val}")
            except OSError:
                print(f"{label} global consent : (not set)")
    except Exception as exc:
        print(f"cannot read permission: {exc}")


def measure_signal(seconds: float = 3.0, gain_db: float = 0.0) -> tuple[int, int]:
    """Record without VAD and report peak/RMS, optionally applying gain."""
    section(f"4. live signal ({seconds:.0f}s, gain {gain_db:+.0f} dB)")
    import math
    import sounddevice as sd

    gain = 10 ** (gain_db / 20.0)
    rate = 16000
    print(">>> SPEAK NOW <<<")
    stream = sd.RawInputStream(samplerate=rate, blocksize=960, channels=1, dtype="int16")
    stream.start()
    peak = 0
    total = 0
    count = 0
    heard = []
    try:
        blocks = int(seconds * rate / 960)
        for _ in range(blocks):
            data, _ov = stream.read(960)
            b = bytes(data)
            n = len(b) // 2
            vals = struct.unpack(f"<{n}h", b)
            boosted = [max(-32768, min(32767, int(v * gain))) for v in vals]
            heard.extend(boosted)
            peak = max(peak, max((abs(v) for v in boosted), default=0))
            total += sum(v * v for v in boosted)
            count += n
    finally:
        stream.stop()
        stream.close()

    rms = math.sqrt(total / count) if count else 0.0
    print(f"peak = {peak:6d} / 32767  ({peak / 32767 * 100:5.2f}%)")
    print(f"rms  = {rms:8.1f}  ({rms / 327.67:5.2f}% full scale)")
    if peak < 50:
        print("VERDICT: microphone delivers NO usable audio.")
        print("  -> Check Windows Settings > Privacy & security > Microphone:")
        print("     'Microphone access' ON, and 'Let desktop apps access your microphone' ON.")
        print("  -> Or the mic is muted in Realtek Audio Console / on a hardware key.")
    elif peak < 800:
        print("VERDICT: very quiet. Software boost or a longer recording is required.")
    else:
        print("VERDICT: signal is healthy.")

    out = Path(r"C:\Users\roryj\AppData\Local\Temp\withkai\diag_mic.wav")
    out.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(struct.pack(f"<{len(heard)}h", *heard))
    print(f"saved  : {out}")
    return peak, len(heard)


def check_stt(wav_path: str | None = None) -> None:
    section("5. speech recognition")
    try:
        import speech_recognition as sr
    except Exception as exc:
        print(f"SpeechRecognition missing: {exc}")
        return
    if not wav_path or not Path(wav_path).exists():
        print("no recorded clip to transcribe")
        return
    rec = sr.Recognizer()
    try:
        with sr.AudioFile(wav_path) as src:
            audio = rec.record(src)
    except Exception as exc:
        print(f"cannot read clip: {exc}")
        return
    for code in ("id-ID", "en-US"):
        try:
            t = time.time()
            text = rec.recognize_google(audio, language=code)
            print(f"{code}: {text!r}  ({time.time() - t:.1f}s)")
        except Exception as exc:
            print(f"{code}: failed ({type(exc).__name__}: {str(exc)[:70]})")


def main() -> int:
    boost = "--boost" in sys.argv
    print("ULTRON microphone diagnosis")
    if not check_backend():
        return 1
    check_devices()
    check_permission()
    peak, _n = measure_signal(seconds=3.0, gain_db=30.0 if boost else 0.0)
    check_stt(r"C:\Users\roryj\AppData\Local\Temp\withkai\diag_mic.wav")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
