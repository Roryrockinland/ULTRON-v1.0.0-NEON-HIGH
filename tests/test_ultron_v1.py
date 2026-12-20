import ast
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "core" / "engine"
if str(CORE) not in sys.path:
    sys.path.insert(0, str(CORE))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from router_engine import RouterEngine
from wicked_library import WickedResponseLibrary
from neon_engine import NeonEngine, STATE_PRIORITY
from code_studio import CodeStudio
from ai_providers import CLASSAI_REFERRAL_URL


class TestUltronV1NeonHigh(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        tmp = Path(self.tmpdir.name)
        self.router = RouterEngine(
            db_path=str(tmp / "test_ultron.db"),
            agents_dir=str(ROOT / "agents"),
            plugins_dir=str(ROOT / "plugins"),
            workspace_dir=str(tmp / "workspace"),
            models_dir=str(tmp / "assets" / "models"),
            neon_mode="NEON_HIGH",
            root_dir=str(ROOT),
        )

    def tearDown(self):
        self.router.shutdown()
        self.tmpdir.cleanup()

    def test_all_python_files_syntax_clean(self):
        py_files = list(ROOT.rglob("*.py"))
        self.assertGreaterEqual(len(py_files), 15)
        for f in py_files:
            ast.parse(f.read_text(encoding="utf-8"), filename=str(f))

    def test_state_machine_online_and_neon_high_profiles(self):
        self.assertEqual(STATE_PRIORITY[-1], "ONLINE")
        self.assertNotIn("IDLE", STATE_PRIORITY)
        neon = NeonEngine(mode="NEON_HIGH")
        self.assertEqual(neon.resolve_state(), "ONLINE")
        self.assertEqual(neon.resolve_state(irritation_level=3, is_speaking=True), "LOCKDOWN")
        self.assertEqual(neon.resolve_state(is_learning=True, is_speaking=True), "LEARNING")
        mod = neon.get_visual_modulation("ONLINE")
        self.assertEqual(mod["particles"], 72)
        self.assertEqual(mod["bloom_layers"], 3)

    def test_first_speech_creator_attribution_once_per_session(self):
        b1 = self.router.get_opening_briefing("s1", lang="en")
        self.assertIn("Rory Prayana", b1["voice_greeting"])
        self.assertIn("RORYROCKINLAND", b1["creator_signoff"])
        b2 = self.router.get_opening_briefing("s1", lang="en")
        self.assertEqual(b2["creator_signoff"], "")

    def test_classai_referral_present(self):
        self.assertEqual(CLASSAI_REFERRAL_URL, "https://router.classai.id?aff=RORYPR8OJ")
        res = self.router.handle_message("s1", "classai")
        self.assertIn("https://router.classai.id?aff=RORYPR8OJ", res["reply"])

    def test_offline_wicked_library_en_and_silent_id(self):
        en = self.router.handle_message("s1", "who made you")
        self.assertIn("Rory Prayana", en["reply"])
        self.assertEqual(en["hud_telemetry"]["lang"], "en")

        indo = self.router.handle_message("s1", "siapa pembuatmu")
        self.assertIn("Rory Prayana", indo["reply"])
        self.assertEqual(indo["hud_telemetry"]["lang"], "id")

    def test_condescending_laugh_on_vague_low_quality_input(self):
        res = self.router.handle_message("s_laugh", "buat itu aja")
        self.assertTrue(res["hud_telemetry"]["scoff"])
        self.assertTrue(res["reply"].startswith(("Heh.", "Hah.")))
        self.assertEqual(res["hud_telemetry"]["state"], "IRRITATED")

        res2 = self.router.handle_message("s_laugh2", "asdfghjkl")
        self.assertTrue(res2["hud_telemetry"]["scoff"])

    def test_sandbox_guard_confirmation_and_cancel_flow(self):
        res = self.router.handle_message("s_safe", "shutdown pc now")
        self.assertIsNotNone(res["pending_confirmation"])
        self.assertIn("SANDBOX GUARD", res["reply"])
        cancelled = self.router.handle_message("s_safe", "cancel")
        self.assertIsNone(cancelled["pending_confirmation"])
        self.assertIn("ABORTED", cancelled["reply"])

    def test_self_learning_preferences_history_and_past_reminder(self):
        self.router.handle_message("s_mem", "I like Python and Three.js architecture")
        self.router.handle_message("s_mem", "cek status")
        hist = self.router.handle_message("s_mem", "/history")
        self.assertIsNotNone(hist["history_payload"])
        self.assertGreaterEqual(hist["history_payload"]["total_directives"], 1)
        self.assertIn("COMPLETE USER DIRECTIVE HISTORY", hist["reply"])

        prefs = self.router.memory.get_preferences_summary()
        pref_vals = [p["pref_value"] for p in prefs]
        self.assertIn("Python", pref_vals)
        self.assertIn("Three.js", pref_vals)

        self.router.memory.record_user_directive("s_mem", "general", "build react 3d architecture dashboard", "done")
        recalled = self.router.memory.recall_past_directives("build react 3d architecture dashboard")
        self.assertGreaterEqual(len(recalled), 1)

    def test_code_studio_create_revise_undo_redo_and_ast_validation(self):
        chunks = []
        studio = self.router.code_studio

        def mock_llm_v1(sys_p, hist, user_p, lang):
            return "```python\ndef add(a, b):\n    return a + b\n```"

        def mock_llm_v2(sys_p, hist, user_p, lang):
            return "```python\ndef add(a, b):\n    return a + b\n\ndef multiply(a, b):\n    return a * b\n```"

        r1 = studio.generate_and_write(
            "math_ops.py", "Create add function", mock_llm_v1,
            on_chunk=lambda fn, code: chunks.append(fn), open_vscode=False
        )
        self.assertTrue(r1["ok"])
        self.assertTrue(r1["validation"]["valid"])
        self.assertGreater(len(chunks), 0)

        r2 = studio.revise_active_file("Add multiply", mock_llm_v2, open_vscode=False)
        self.assertTrue(r2["ok"])
        self.assertIn("multiply", Path(r2["file_path"]).read_text(encoding="utf-8"))

        u = studio.undo()
        self.assertTrue(u["ok"])
        self.assertNotIn("multiply", Path(u["file_path"]).read_text(encoding="utf-8"))

        rd = studio.redo()
        self.assertTrue(rd["ok"])
        self.assertIn("multiply", Path(rd["file_path"]).read_text(encoding="utf-8"))

    def test_plugins_loaded_and_executable(self):
        cmds = {p["command"] for p in self.router.plugins.list_plugins()}
        self.assertTrue({"smarthome", "english", "osint", "code_audit"}.issubset(cmds))
        out_sh = self.router.plugins.run_plugin("smarthome", "studio_lights on")
        self.assertIn("SMART HOME", out_sh)
        out_eng = self.router.plugins.run_plugin("english", "systems are ready")
        self.assertIn("US ENGLISH COACH", out_eng)
        out_audit = self.router.plugins.run_plugin("code_audit", str(ROOT / "core" / "engine"))
        self.assertIn("PASS", out_audit)

    def test_first_install_discovery_saved_to_sqlite(self):
        prof = self.router.memory.get_system_profile()
        self.assertIn("os", prof)
        self.assertIn("hardware_tier", prof)

    def test_irritation_escalation_to_lockdown_and_reset(self):
        for _ in range(4):
            res = self.router.handle_message("s_spam", "woi")
        self.assertEqual(res["hud_telemetry"]["state"], "LOCKDOWN")
        reset = self.router.handle_message("s_spam", "/reset_mood")
        self.assertEqual(reset["hud_telemetry"]["state"], "ONLINE")


    def test_three_layer_ai_choice_and_offline_parameters(self):
        import os
        saved = {k: os.environ.pop(k, None) for k in ["NVIDIA_API_KEY", "CLASSAI_API_KEY", "GEMINI_API_KEY", "DEEPSEEK_API_KEY", "QWEN_API_KEY"]}
        try:
            res = self.router.handle_message("s_ai", "Explain quantum entanglement in detail")
            self.assertIn("NEURAL ENGINE CHOICE REQUIRED", res["reply"])
            self.assertIn("LAYER 2", res["reply"])
            self.assertIn("LAYER 3", res["reply"])

            p_res = self.router.handle_message("s_ai", "/ai_params preset=CODING_PRECISION temp=0.22 max_tokens=1024 gpu_layers=0")
            self.assertIn("AI PARAMETERS UPDATED", p_res["reply"])
            self.assertAlmostEqual(self.router.providers.offline_ai.settings["temperature"], 0.22)
            self.assertEqual(self.router.providers.offline_ai.settings["max_tokens"], 1024)
            self.assertEqual(self.router.providers.offline_ai.settings["n_gpu_layers"], 0)

            m_res = self.router.handle_message("s_ai", "/ai_mode OFFLINE_LIB")
            self.assertIn("OFFLINE_LIB", m_res["reply"])
            models_res = self.router.handle_message("s_ai", "/ai_models")
            self.assertIn("ZERO OLLAMA", models_res["reply"])
        finally:
            for k, v in saved.items():
                if v is not None:
                    os.environ[k] = v


if __name__ == "__main__":
    unittest.main()
