"""Find which input device (if any) actually delivers audio."""

from __future__ import annotations

import struct
import sys

import sounddevice as sd


def probe(index: int, seconds: float = 1.2) -> tuple[int, int]:
    info = sd.query_devices(index)
    rate = int(info["default_samplerate"])
    ch = min(2, int(info["max_input_channels"]))
    stream = sd.RawInputStream(
        device=index,
        samplerate=rate,
        blocksize=int(rate * 0.05),
        channels=ch,
        dtype="int16",
    )
    stream.start()
    peak = 0
    total = 0
    count = 0
    try:
        blocks = int(seconds / 0.05)
        for _ in range(blocks):
            data, _ov = stream.read(int(rate * 0.05))
            vals = struct.unpack(f"<{len(data) // 2}h", bytes(data))
            peak = max(peak, max((abs(v) for v in vals), default=0))
            total += sum(v * v for v in vals)
            count += len(vals)
    finally:
        stream.stop()
        stream.close()
    rms = (total / count) ** 0.5 if count else 0.0
    return peak, int(rms)


def main() -> int:
    print("Probing every input device (stay quiet, then: this shows the FLOOR")
    print("noise of each mic; a live mic usually reads > 30 even in silence).\n")
    results = []
    for idx, d in enumerate(sd.query_devices()):
        if d.get("max_input_channels", 0) <= 0:
            continue
        name = d["name"][:44]
        try:
            peak, rms = probe(idx)
            verdict = "SIGNAL" if peak > 200 else ("floor" if peak > 5 else "DEAD")
            print(f"[{idx:3}] {name:44} peak={peak:6d} rms={rms:5d}  {verdict}")
            results.append((idx, name, peak, rms))
        except Exception as exc:
            print(f"[{idx:3}] {name:44} cannot open: {str(exc)[:40]}")

    live = [r for r in results if r[2] > 200]
    print()
    if live:
        best = max(live, key=lambda r: r[2])
        print(f"BEST DEVICE: [{best[0]}] {best[1]} (peak {best[2]})")
    else:
        print("No device delivers audio. The microphone is blocked or muted at the")
        print("hardware/OS level, not in the application.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
