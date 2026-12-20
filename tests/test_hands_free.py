import threading
import time
import unittest

from desktop_ui.ultron_voice import UltronVoiceEngine


class HandsFreeTests(unittest.TestCase):
    def test_turn_waits_until_reply_completes(self):
        heard = threading.Event()
        calls = []
        engine = UltronVoiceEngine(on_transcript=lambda text: heard.set())
        engine._sr = object()

        def capture(lang_hint):
            calls.append(lang_hint)
            return "hello" if len(calls) == 1 else None

        engine._capture_single_phrase = capture
        engine.start_voice_conversation()
        self.assertTrue(heard.wait(2))
        time.sleep(0.1)
        self.assertEqual(len(calls), 1)
        engine.complete_voice_turn()
        deadline = time.monotonic() + 2
        while len(calls) < 2 and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertGreaterEqual(len(calls), 2)
        engine.stop_voice_conversation()
        engine._loop_thread.join(2)
        self.assertFalse(engine._loop_thread.is_alive())

    def test_missing_recognition_does_not_claim_started(self):
        notices = []
        engine = UltronVoiceEngine(on_voice_error=notices.append)
        engine._sr = None
        engine.start_voice_conversation()
        self.assertFalse(engine.hands_free_loop)
        self.assertTrue(notices)

    def test_one_shot_does_not_compete_with_loop(self):
        engine = UltronVoiceEngine()
        engine.hands_free_loop = True
        engine._listen_worker = lambda lang: self.fail("started a second listener")
        engine.listen_once()


if __name__ == "__main__":
    unittest.main()
