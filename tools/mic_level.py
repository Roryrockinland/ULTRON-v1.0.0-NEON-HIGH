"""Read (and optionally fix) the Windows microphone mute/volume state."""

import sys

from comtypes import CLSCTX_ALL
from ctypes import POINTER, cast

from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume


def read_mic() -> None:
    mic = AudioUtilities.GetMicrophone()
    if mic is None:
        print("No default microphone endpoint found.")
        return
    device = mic._dev if hasattr(mic, "_dev") else mic
    vol = cast(
        device.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None),
        POINTER(IAudioEndpointVolume),
    )
    v = vol.GetMasterVolumeLevelScalar()
    mute = vol.GetMute()
    name = getattr(mic, "FriendlyName", "default microphone")
    print(f"endpoint : {name}")
    print(f"volume   : {v * 100:.1f}%")
    print(f"muted    : {bool(mute)}")

    try:
        print(f"peak now : {vol.GetPeakValue():.4f}")
    except Exception:
        pass
    return v, mute


def fix_mic(level: float = 0.85) -> None:
    mic = AudioUtilities.GetMicrophone()
    device = mic._dev if hasattr(mic, "_dev") else mic
    vol = cast(
        device.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None),
        POINTER(IAudioEndpointVolume),
    )
    vol.SetMute(0, None)
    vol.SetMasterVolumeLevelScalar(level, None)
    print(
        f"\nApplied: mute=0 volume={level * 100:.0f}% -> "
        f"now {vol.GetMasterVolumeLevelScalar() * 100:.1f}%, mute={bool(vol.GetMute())}"
    )


if __name__ == "__main__":
    read_mic()
    if len(sys.argv) > 1 and sys.argv[1] == "fix":
        fix_mic()
