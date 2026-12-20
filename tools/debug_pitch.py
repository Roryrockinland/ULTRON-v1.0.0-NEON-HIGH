import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from desktop_ui.ultron_voice import UltronVoiceEngine, _read_wav, apply_ultron_dsp, _detect_pitch

sr, base = _read_wav(r"C:\Users\roryj\AppData\Local\Temp\withkai\voice_raw.wav")
eng = UltronVoiceEngine()
print("pitch_shift param =", eng.signature.pitch_shift)
proc, play_rate = apply_ultron_dsp(base, sr, eng.signature)
print(f"in len={len(base)}  out len={len(proc)}  ratio={len(proc)/len(base):.4f}  play_rate={play_rate}")
print("expected len if x0.78 applied:", int(len(base) / 0.78))

# isolate: does resample alone change the measured pitch of the real speech?
from desktop_ui.ultron_voice import _resample
r = _resample(base, 0.78)
print(f"resample-only: len={len(r)}  pitch@orig_sr={_detect_pitch(r, sr):.1f}")
