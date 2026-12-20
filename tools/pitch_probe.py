"""Robust pitch analysis using an octave-aware (lowest strong peak) autocorrelation."""
import math
import sys
import wave


def load(path):
    with wave.open(path, "rb") as w:
        sr, ch, sw = w.getframerate(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(w.getnframes())
    n = len(raw) // 2
    ints = __import__("struct").unpack(f"<{n}h", raw)
    if ch == 2:
        ints = ints[0::2]
    return sr, [x / 32768.0 for x in ints]


def pitch(path, fmin=55.0, fmax=420.0):
    sr, s = load(path)
    frame, hop = 2048, 512
    lo, hi = int(sr / fmax), int(sr / fmin)
    ests = []
    for start in range(0, len(s) - frame, hop):
        seg = s[start:start + frame]
        if sum(x * x for x in seg) / frame < 1e-4:
            continue
        mean = sum(seg) / frame
        seg = [x - mean for x in seg]
        energy = sum(x * x for x in seg)
        if energy <= 0:
            continue
        # normalised autocorrelation
        corr = [0.0] * (hi + 1)
        for lag in range(lo, min(hi, frame - 1) + 1):
            num = sum(seg[i] * seg[i + lag] for i in range(frame - lag))
            den = math.sqrt((sum(x * x for x in seg[:frame - lag])) * (sum(x * x for x in seg[lag:])))
            corr[lag] = num / den if den > 1e-9 else 0.0
        peak = max(corr[lo:hi + 1])
        if peak < 0.35:
            continue
        # lowest lag whose correlation is close to the global peak => avoids octave errors
        thresh = peak * 0.85
        chosen = next((lag for lag in range(lo, hi + 1) if corr[lag] >= thresh), None)
        if chosen:
            ests.append(sr / chosen)
    ests.sort()
    return (ests[len(ests) // 2] if ests else 0.0), len(ests)


if __name__ == "__main__":
    for p in sys.argv[1:]:
        hz, n = pitch(p)
        print(f"{p}\n  pitch={hz:6.1f} Hz  (voiced frames analysed: {n})")
