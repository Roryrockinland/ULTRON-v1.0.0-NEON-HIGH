"""Measure voice character without numpy: pitch (autocorrelation), duration, energy envelope."""
import math
import struct
import sys
import wave


def load(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        ch = w.getnchannels()
        sw = w.getsampwidth()
        raw = w.readframes(w.getnframes())
    assert sw == 2, "expected 16-bit PCM"
    n = len(raw) // 2
    samples = list(struct.unpack(f"<{n}h", raw))
    if ch == 2:
        samples = samples[0::2]
    return sr, samples


def detect_pitch(samples, sr, frame=1024, hop=512):
    """Autocorrelation pitch tracker over voiced frames. Returns median Hz."""
    lo, hi = int(sr / 400), int(sr / 60)  # 60..400 Hz search
    pitches = []
    for start in range(0, len(samples) - frame, hop):
        seg = samples[start:start + frame]
        energy = sum(x * x for x in seg) / frame
        if energy < 250_000:
            continue
        best, best_val = 0, 0.0
        mean = sum(seg) / frame
        seg = [x - mean for x in seg]
        norm = math.sqrt(sum(x * x for x in seg)) or 1.0
        for lag in range(lo, min(hi, frame - 1)):
            corr = sum(seg[i] * seg[i + lag] for i in range(frame - lag)) / (frame - lag)
            corr /= norm / math.sqrt(frame)
            if corr > best_val:
                best_val, best = corr, lag
        if best > 0:
            pitches.append(sr / best)
    pitches.sort()
    return pitches[len(pitches) // 2] if pitches else 0.0


def describe(path):
    sr, s = load(path)
    dur = len(s) / sr
    peak = max(abs(x) for x in s) / 32768.0
    rms = math.sqrt(sum(x * x for x in s) / len(s)) / 32768.0
    pitch = detect_pitch(s, sr)
    print(f"{path}")
    print(f"  duration={dur:5.2f}s  samplerate={sr}  pitch_median={pitch:6.1f} Hz  "
          f"peak={peak:.3f}  rms={rms:.4f}")
    return {"dur": dur, "pitch": pitch, "peak": peak, "rms": rms}


if __name__ == "__main__":
    for p in sys.argv[1:]:
        describe(p)
