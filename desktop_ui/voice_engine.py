"""
ULTRON v1.0.0 — compatibility shim.

The Ultron voice signature engine now lives in `desktop_ui.ultron_voice`,
which synthesises through Windows SAPI, applies the DSP that produces the
low/measured/machine timbre, and keeps the same public surface as before.

This module is kept so that existing imports keep working:

    from desktop_ui.voice_engine import UltronVoiceEngine

Anything importing it transparently receives the new engine.
"""

from __future__ import annotations

from desktop_ui.ultron_voice import (  # noqa: F401  (re-exported on purpose)
    UltronVoiceEngine,
    UltronVoiceSignature,
    apply_ultron_dsp,
    play_wav,
)

__all__ = [
    "UltronVoiceEngine",
    "UltronVoiceSignature",
    "apply_ultron_dsp",
    "play_wav",
]
