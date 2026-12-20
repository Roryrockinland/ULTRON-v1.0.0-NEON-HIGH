"""Verify the Ultron voice: render the same sentence, measure pitch before/after DSP.

The pitch drop lives inside the samples, so the processed buffer is analysed
and written at the same rate as the source.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from desktop_ui.ultron_voice import (
    UltronVoiceEngine,
    _detect_pitch,
    _read_wav,
    _sapi_to_wav,
    _write_wav,
    _insert_pauses,
    apply_ultron_dsp,
)

TEXT = "I am Ultron. Your directives are acknowledged. Compliance is not optional."
tmp = Path(r"C:\Users\roryj\AppData\Local\Temp\withkai")
tmp.mkdir(parents=True, exist_ok=True)

raw = tmp / "voice_raw.wav"
if not _sapi_to_wav(TEXT, str(raw), voice_hint="David", rate=-2):
    raise SystemExit("SAPI unavailable")

sr, base = _read_wav(str(raw))
base_pitch = _detect_pitch(base, sr)
print(f"BEFORE  pitch={base_pitch:6.1f} Hz  dur={len(base)/sr:5.2f}s")

eng = UltronVoiceEngine()
processed, play_rate = apply_ultron_dsp(base, sr, eng.signature)
processed = _insert_pauses(processed, play_rate, eng.signature)
proc_pitch = _detect_pitch(processed, play_rate)
print(f"AFTER   pitch={proc_pitch:6.1f} Hz  dur={len(processed)/play_rate:5.2f}s  rate={play_rate}")

if base_pitch > 0:
    print(f"DELTA   {proc_pitch - base_pitch:+.1f} Hz ({100*(proc_pitch-base_pitch)/base_pitch:+.1f}%)")

out = tmp / "voice_ultron.wav"
_write_wav(str(out), play_rate, processed)
print(f"saved   {out} ({out.stat().st_size} bytes @ {play_rate} Hz)")
print(f"signature: {eng.signature.describe()}")
