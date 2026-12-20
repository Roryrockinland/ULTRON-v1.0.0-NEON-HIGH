import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from desktop_ui import ultron_voice as voice


class VoiceDSPTests(unittest.TestCase):
    def test_pitch_duration_and_output_bounds(self):
        sr = 16000
        samples = [0.3 * math.sin(2 * math.pi * 200 * i / sr) for i in range(sr)]
        sig = voice.UltronVoiceSignature()
        output, output_sr = voice.apply_ultron_dsp(samples, sr, sig)
        crossings = sum(a <= 0 < b for a, b in zip(output, output[1:]))
        pitch = crossings / (len(output) / sr)
        self.assertEqual(output_sr, sr)
        # The DSP resamples by `pitch_shift` (0.97 = barely stretched, i.e. a
        # light voice rather than the old 0.88 drag).
        self.assertAlmostEqual(len(output) / len(samples), 1 / sig.pitch_shift, places=3)
        self.assertAlmostEqual(pitch, 200 * sig.pitch_shift, delta=3)
        self.assertLessEqual(max(map(abs, output)), 0.921)

    def test_silence_and_empty(self):
        sig = voice.UltronVoiceSignature()
        self.assertEqual(voice.apply_ultron_dsp([], 16000, sig), ([], 16000))
        output, _ = voice.apply_ultron_dsp([0.0] * 1600, 16000, sig)
        self.assertTrue(all(x == 0 for x in output))

    def test_comb_mix_changes_resonance(self):
        sr = 16000
        # A 0.5 s tone gives the comb enough time to superimpose a delayed copy;
        # a lone impulse is too short for the band-limited filters to show it.
        tone = [0.3 * math.sin(2 * math.pi * 180 * i / sr) for i in range(sr // 2)]
        dry = voice.UltronVoiceSignature()
        dry.pitch_shift = 1.0
        dry.comb_mix = 0.0
        wet = voice.UltronVoiceSignature()
        wet.pitch_shift = 1.0
        wet.comb_mix = 0.3
        a, _ = voice.apply_ultron_dsp(tone, sr, dry)
        b, _ = voice.apply_ultron_dsp(tone, sr, wet)
        diff = sum(abs(x - y) for x, y in zip(a, b)) / len(a)
        self.assertGreater(diff, 0.005, f"comb mix had no audible effect (mean diff {diff:.5f})")

    def test_render_keeps_cadence_and_cleans_up_raw_wav(self):
        sr = 8000
        samples = [0.2 * math.sin(2 * math.pi * 180 * i / sr) for i in range(sr * 3)]
        def synth(text, path, voice_hint=None, rate=-2):
            voice._write_wav(path, sr, samples)
            return True
        with tempfile.TemporaryDirectory() as tmp:
            target = str(Path(tmp) / 'render.wav')
            engine = voice.UltronVoiceEngine()
            with patch.object(voice, '_sapi_to_wav', side_effect=synth):
                self.assertEqual(engine.render_to_wav('test sentence', target), target)
            actual_sr, output = voice._read_wav(target)
            # apply_ultron_dsp resamples the buffer to len/pitch_shift frames and
            # asks for a raised play rate; render_to_wav applies playback_speed on
            # top of that. So the header rate rises, while the FRAME COUNT only
            # reflects the pitch resample - players reading the higher rate are
            # what makes the speech faster. Assert both facts rather than a
            # magic duration constant.
            self.assertAlmostEqual(
                actual_sr,
                sr * engine.signature.playback_speed,
                delta=max(8, sr * engine.signature.playback_speed * 0.01),
            )
            self.assertGreater(actual_sr, sr, "voice must be rendered faster than the source")
            expected_frames = len(samples) / engine.signature.pitch_shift
            self.assertAlmostEqual(len(output), expected_frames, delta=max(8, expected_frames * 0.03))
            self.assertFalse(Path(target + '.raw.wav').exists())


if __name__ == '__main__':
    unittest.main()
