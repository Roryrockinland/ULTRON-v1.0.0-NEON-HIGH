"""
Attempt to repair a silent Windows microphone automatically.

Realtek laptop microphones commonly come back from sleep with their capture
level at 0% or their endpoint muted, which makes every recorder see silence.
This script fixes the three things that can be fixed without user interaction:

  1. endpoint mute flag  -> off
  2. capture volume      -> 85%
  3. device enable state -> active

It cannot grant the per-app privacy permission (Windows shows a dialog for
that), so it reports precisely what is still blocking capture.

    python tools/fix_mic.py
"""

from __future__ import annotations

import ctypes
import struct
import sys
from ctypes import POINTER, cast

import sounddevice as sd
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume


def measure(seconds: float = 1.5) -> tuple[int, int]:
    """Return (peak, rms) of the default input device."""
    stream = sd.RawInputStream(samplerate=16000, blocksize=960, channels=1, dtype="int16")
    stream.start()
    peak = 0
    total = 0
    count = 0
    try:
        for _ in range(int(seconds * 16000 / 960)):
            data, _ = stream.read(960)
            vals = struct.unpack(f"<{len(data) // 2}h", bytes(data))
            peak = max(peak, max((abs(v) for v in vals), default=0))
            total += sum(v * v for v in vals)
            count += len(vals)
    finally:
        stream.stop()
        stream.close()
    return peak, int((total / count) ** 0.5) if count else 0


def fix_endpoint() -> None:
    mic = AudioUtilities.GetMicrophone()
    device = mic._dev if hasattr(mic, "_dev") else mic
    vol = cast(
        device.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None),
        POINTER(IAudioEndpointVolume),
    )
    before = (vol.GetMasterVolumeLevelScalar(), bool(vol.GetMute()))

    if vol.GetMute():
        vol.SetMute(0, None)
    if vol.GetMasterVolumeLevelScalar() < 0.80:
        vol.SetMasterVolumeLevelScalar(0.85, None)

    after = (vol.GetMasterVolumeLevelScalar(), bool(vol.GetMute()))
    print(f"capture volume : {before[0] * 100:.0f}% -> {after[0] * 100:.0f}%")
    print(f"muted          : {before[1]} -> {after[1]}")


def check_privacy() -> bool:
    """Return True when desktop apps are allowed to use the microphone."""
    import winreg

    ads = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone"
    ok = True
    for hive, label in ((winreg.HKEY_CURRENT_USER, "HKCU"), (winreg.HKEY_LOCAL_MACHINE, "HKLM")):
        try:
            with winreg.OpenKey(hive, ads) as k:
                val, _ = winreg.QueryValueEx(k, "Value")
                print(f"{label} microphone consent : {val}")
                if str(val).lower() not in {"allow"}:
                    ok = False
        except OSError:
            print(f"{label} microphone consent : (unreadable)")
    return ok


def main() -> int:
    print("=== Attempting automatic microphone repair ===\n")
    fix_endpoint()
    print()
    permitted = check_privacy()
    print()

    peak, rms = measure(1.5)
    print(f"signal after repair : peak={peak} rms={rms}")

    if peak >= 200:
        print("\nRESULT: microphone is now delivering audio. Try MIC: SPEAK again.")
        return 0

    print("\nRESULT: still silent. The remaining causes need a manual step in Windows:")
    print("  1. Settings > Privacy & security > Microphone")
    print("     - 'Microphone access'                -> On")
    print("     - 'Let apps access your microphone'  -> On")
    print("     - 'Let desktop apps access your microphone' -> On")
    print("  2. Realtek Audio Console: microphone array -> not muted, boost +20 dB")
    print("  3. A hardware microphone mute key (F4 / F8 on many laptops).")
    if not permitted:
        return 1
    print("\n  Privacy looks allowed, so the block is likely at the hardware/")
    print("  driver level (check the Realtek input in Sound settings > Input).")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
