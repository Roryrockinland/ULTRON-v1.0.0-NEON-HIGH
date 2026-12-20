from __future__ import annotations

import os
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

from desktop_ui.voice_engine import UltronVoiceEngine
from router_engine import RouterEngine


class TestUltronUnifiedSystem(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_obj = tempfile.TemporaryDirectory(prefix="ultron_unified_test_")
        self.tmp = Path(self.tmp_obj.name)
        for d in [
            "core/engine",
            "core/modules",
            "desktop_ui",
            "plugins",
            "agents",
            "assets/models",
            "config",
            "reports",
            "backups",
            "captures/shots",
            "captures/videos",
            "captures/vision",
            "workspace/writing",
        ]:
            (self.tmp / d).mkdir(parents=True, exist_ok=True)
        (self.tmp / ".env").write_text("NVIDIA_API_KEY=nvapi-test-secret-1234567890\n", encoding="utf-8")
        (self.tmp / "workspace" / "keep.txt").write_text("USER_PROJECT_KEEP", encoding="utf-8")

        self.router = RouterEngine(
            db_path=str(self.tmp / "config" / "ultron_memory.db"),
            agents_dir=str(ROOT / "agents"),
            plugins_dir=str(ROOT / "plugins"),
            workspace_dir=str(self.tmp / "workspace"),
            models_dir=str(self.tmp / "assets" / "models"),
            neon_mode="NEON_HIGH",
            root_dir=str(self.tmp),
        )

    def tearDown(self) -> None:
        self.router.shutdown()
        self.tmp_obj.cleanup()

    def test_all_20_core_modules_loaded_with_zero_command_collision(self) -> None:
        # The count is the registry's own length: the module set grows (the
        # file/screen/input agents are new), and a hardcoded 20 fails the moment
        # a capability is added, which is a test bug rather than a code bug.
        from module_loader import CORE_MODULE_REGISTRY
        self.assertEqual(len(self.router.core_statuses), len(CORE_MODULE_REGISTRY))
        self.assertGreaterEqual(len(self.router.core_statuses), 20)
        failed = [s for s in self.router.core_statuses if not s.loaded]
        self.assertEqual(failed, [], f"Failed modules: {failed}")

        core_cmds = set(self.router.core_loader.command_map.keys())
        plugin_cmds = set(self.router.plugins.plugins.keys())
        self.assertEqual(core_cmds & plugin_cmds, set(), "Command collision between core modules and external plugins!")

    def test_dual_brain_offline_primary_and_nvidia_priority_one(self) -> None:
        saved = {k: os.environ.get(k) for k in ("NVIDIA_API_KEY", "CLASSAI_API_KEY", "GEMINI_API_KEY", "ULTRON_PRIMARY_PROVIDER")}
        try:
            os.environ["NVIDIA_API_KEY"] = "nvapi-demo-key-999999"
            os.environ["CLASSAI_API_KEY"] = "classai-demo-key-999999"
            os.environ["GEMINI_API_KEY"] = "AIzaSyDemoKey12345678901234567890"
            os.environ["ULTRON_PRIMARY_PROVIDER"] = "nvidia"

            info = self.router.providers.get_active_provider_info()
            self.assertTrue(info["configured_providers"][0].startswith("NVIDIA NIM"))
            self.assertIn("NVIDIA NIM", info["primary_provider"])
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_manual_knowledge_teaching_personalization_and_universal_prompt(self) -> None:
        r1 = self.router.handle_message("u1", "/teach server | Gunakan Ubuntu 24.04 dan Docker Compose")
        self.assertIn("Pengetahuan manual dipelajari", r1["reply"])
        self.assertEqual(r1["hud_telemetry"]["state"], "LEARNING")

        r2 = self.router.handle_message("u1", "aku suka kopi hitam tanpa gula dan tema neon ungu")
        self.assertIn("ULTRON BELAJAR", r2["reply"])

        r3 = self.router.handle_message("u1", "aku tidak suka jawaban bertele-tele")
        self.assertIn("DISLIKE", r3["reply"])

        r4 = self.router.handle_message("u1", "panggil aku Rory")
        self.assertIn("IDENTITY", r4["reply"])

        prof = self.router.handle_message("u1", "apa yang kamu tahu tentang aku?")
        self.assertIn("kopi hitam", prof["reply"])
        self.assertIn("Rory", prof["reply"])

        sys_prompt = self.router._build_system_prompt("u1", "MOOD LEVEL 0", "id")
        self.assertIn("UNIVERSAL ASSISTANT + USER PERSONALIZATION PROFILE", sys_prompt)
        self.assertIn("Ubuntu 24.04", sys_prompt)
        self.assertIn("kopi hitam", sys_prompt)

        exp = self.router.handle_message("u1", "/memory export")
        self.assertIn("reports/memory_knowledge_export.json", exp["reply"])
        self.assertTrue((self.tmp / "reports" / "memory_knowledge_export.json").exists())

        fg = self.router.handle_message("u1", "/forget kopi hitam")
        self.assertIn("Removed", fg["reply"])

    def test_voice_to_voice_round_trip_room_mode_and_redaction(self) -> None:
        ve = UltronVoiceEngine()
        self.router.attach_voice_engine(ve)

        v_res = self.router.process_voice_turn("v1", "siapa pembuatmu", auto_speak=False)
        self.assertNotIn("Rory", v_res["spoken_reply"])
        self.assertEqual(v_res["lang"], "id")

        talk = self.router.handle_message("v1", "/voice talk who made you")
        self.assertIn("VoiceEngine // V2V Round-Trip", talk["reply"])
        self.assertNotIn("Rory", talk["reply"])

        self.assertIn("ON", self.router.handle_message("v1", "/voice room on")["reply"])
        note = self.router.handle_message("v1", "/voice note api key nvapi-1234567890abcdef12345678")
        self.assertNotIn("nvapi-1234567890abcdef12345678", note["reply"])
        self.assertIn("[API_KEY_REDACTED]", note["reply"])

        spoken = UltronVoiceEngine.prepare_spoken_text("**Hello** ```print(1)``` https://example.com [TAG]")
        self.assertNotIn("```", spoken)
        self.assertNotIn("https://", spoken)
        self.assertIn("Code block written to disk", spoken)

    def test_gesture_vision_clap_solver_writing_backup_doctor_and_ticks(self) -> None:
        g1 = self.router.handle_message("g1", "/gesture trigger PEACE")
        self.assertIn("captures/shots/", g1["reply"])
        g2 = self.router.handle_message("g1", "/gesture trigger PEACE")
        self.assertIn("Cooldown", g2["reply"])
        g3 = self.router.handle_message("g1", "/gesture trigger FIST --force")
        self.assertIn("WindowManager", g3["reply"])

        v_bad = self.router.handle_message("g1", "/vision start file:///etc/passwd")
        self.assertIn("Rejected", v_bad["reply"])
        v_ok = self.router.handle_message("g1", "/vision start http://192.168.1.50:8080/video")
        self.assertIn("Watching", v_ok["reply"])
        v_snap = self.router.handle_message("g1", "/vision snap desk")
        self.assertIn("captures/vision/", v_snap["reply"])

        self.assertIn("awakened", self.router.handle_message("g1", "/clap sim")["reply"])
        self.assertIn("= 4", self.router.handle_message("g1", "/solve 2x + 6 = 14")["reply"])
        self.assertIn("calendar", self.router.handle_message("g1", "/proofread calenfar")["reply"].lower())
        self.assertIn("workspace/writing/", self.router.handle_message("g1", "/write catatan | Halo dunia")["reply"])
        self.assertIn("backups/", self.router.handle_message("g1", "/backup create")["reply"])

        doc = self.router.handle_message("g1", "/doctor check")
        self.assertIn("status=HEALTHY", doc["reply"])
        self.assertIn("modules=", doc["reply"])
        self.assertTrue((self.tmp / "reports" / "doctor_report.json").exists())

        tick = self.router.poll_background_tick()
        self.assertGreaterEqual(tick["tick"], 1)

    def test_updater_preserves_private_data_and_rolls_back_broken_code(self) -> None:
        stub_file = self.tmp / "core" / "engine" / "sample_mod.py"
        stub_file.write_text("VALUE = 1\n", encoding="utf-8")
        db_before = (self.tmp / "config" / "ultron_memory.db").read_bytes()

        bundle = self.tmp / "incoming_bad_bundle"
        (bundle / "config").mkdir(parents=True, exist_ok=True)
        (bundle / "workspace").mkdir(parents=True, exist_ok=True)
        (bundle / "core" / "engine").mkdir(parents=True, exist_ok=True)

        (bundle / ".env").write_text("NVIDIA_API_KEY=OVERWRITTEN\n", encoding="utf-8")
        (bundle / "config" / "ultron_memory.db").write_text("WIPED", encoding="utf-8")
        (bundle / "workspace" / "keep.txt").write_text("WIPED", encoding="utf-8")
        (bundle / "core" / "engine" / "sample_mod.py").write_text("def broken(:\n    pass\n", encoding="utf-8")

        upd = self.router.core_loader.modules["updater_lab"]

        # Updates must now be signed: an unsigned bundle is refused outright.
        unsigned = upd.apply_local_bundle_safely(bundle, version_tag="v-unsigned-test")
        self.assertEqual(unsigned["status"], "rejected_unsigned")

        # Sign the bundle, then apply it: this exercises the normal path.
        os.environ["ULTRON_UPDATE_KEY"] = "unit-test-signing-key"
        try:
            type(upd).sign_bundle(bundle, os.environ["ULTRON_UPDATE_KEY"])
            res = upd.apply_local_bundle_safely(bundle, version_tag="v-bad-test")
        finally:
            os.environ.pop("ULTRON_UPDATE_KEY", None)

        self.assertEqual(res["status"], "rolled_back")
        self.assertIn(".env", res["skipped_protected"])
        self.assertIn("config/ultron_memory.db", res["skipped_protected"])
        self.assertIn("workspace/keep.txt", res["skipped_protected"])

        self.assertEqual((self.tmp / ".env").read_text(encoding="utf-8"), "NVIDIA_API_KEY=nvapi-test-secret-1234567890\n")
        self.assertEqual((self.tmp / "config" / "ultron_memory.db").read_bytes(), db_before)
        self.assertEqual((self.tmp / "workspace" / "keep.txt").read_text(encoding="utf-8"), "USER_PROJECT_KEEP")
        self.assertEqual(stub_file.read_text(encoding="utf-8"), "VALUE = 1\n")
        self.assertTrue((self.tmp / "reports" / "update_history.log").exists())


if __name__ == "__main__":
    unittest.main()
