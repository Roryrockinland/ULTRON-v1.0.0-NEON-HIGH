"""Prove the microphone actually captures audio (not just that a device exists)."""

import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from desktop_ui.mic_capture import (
    SoundDeviceRecorder,
    backend_available,
    default_input_name,
    list_input_devices,
)

print("backend available :", backend_available())
print("default input     :", default_input_name())
devs = list_input_devices()
print(f"input devices     : {len(devs)}")
for d in devs[:6]:
    print(f"   [{d['index']:3}] {d['name'][:48]:48} ch={d['channels']}")

out = Path(r"C:\Users\roryj\AppData\Local\Temp\withkai\mic_test.wav")
rec = SoundDeviceRecorder(sample_rate=16000, channels=1)
peak = {"v": 0.0}


def on_level(v):
    peak["v"] = max(peak["v"], v)


print("\nRECORDING: say something within 5 seconds...")
ok, reason = rec.record_phrase(str(out), timeout=5.0, phrase_limit=6.0, on_level=on_level)
print("result            :", ok, reason)

if out.exists():
    with wave.open(str(out), "rb") as w:
        n = w.getnframes()
        print(f"captured          : {n / w.getframerate():.2f}s @ {w.getframerate()} Hz "
              f"ch={w.getnchannels()} width={w.getsampwidth() * 8}bit -> {w.getframerate()}")
    print(f"peak level seen   : {peak['v']:.3f}")
