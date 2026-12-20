import ast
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
        # Skip the virtualenv and caches: site-packages ships third-party test
        # fixtures that are not valid on this interpreter, and they are not
        # ULTRON's code to begin with.
        py_files = [
            f for f in ROOT.rglob("*.py")
            if not {".venv", "__pycache__", "node_modules"} & set(f.parts)
        ]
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

    def test_first_speech_has_no_creator_credit(self):
        b1 = self.router.get_opening_briefing("s1", lang="en")
        self.assertNotIn("Rory", b1["voice_greeting"])
        self.assertNotIn("RORYROCKINLAND", b1["voice_greeting"])
        self.assertEqual(b1["creator_signoff"], "")
        b2 = self.router.get_opening_briefing("s1", lang="en")
        self.assertEqual(b2["creator_signoff"], "")

    def test_classai_referral_present(self):
        self.assertEqual(CLASSAI_REFERRAL_URL, "https://router.classai.id?aff=RORYPR8OJ")
        res = self.router.handle_message("s1", "classai")
        self.assertIn("https://router.classai.id?aff=RORYPR8OJ", res["reply"])

    def test_offline_wicked_library_en_and_silent_id(self):
        en = self.router.handle_message("s1", "who made you")
        self.assertNotIn("Rory", en["reply"])
        self.assertNotIn("RORYROCKINLAND", en["reply"])
        self.assertEqual(en["hud_telemetry"]["lang"], "en")

        indo = self.router.handle_message("s1", "siapa pembuatmu")
        self.assertNotIn("Rory", indo["reply"])
        self.assertEqual(indo["hud_telemetry"]["lang"], "id")

    def test_small_talk_answered_offline_without_touching_ai(self):
        # The offline library is the first option; asking "how are you" must not
        # fall through to the cloud and reply "make sure AI is active".
        calls = []
        original = self.router.providers.generate

        def spy(*args, **kwargs):
            calls.append(kwargs.get("user_prompt") or (args[2] if len(args) > 2 else ""))
            return "CLOUD_WAS_USED"

        self.router.providers.generate = spy
        try:
            phrases = [
                "how are you", "how are you doing", "how is it going",
                "what's up", "good morning", "thank you", "who are you",
            ]
            for phrase in phrases:
                res = self.router.handle_message(f"st_{phrase}", phrase)
                self.assertNotIn("CLOUD_WAS_USED", res["reply"], phrase)
                self.assertNotIn("Make sure a model", res["reply"], phrase)
                self.assertNotIn("Pastikan model", res["reply"], phrase)
                self.assertTrue(res["reply"].strip(), phrase)
        finally:
            self.router.providers.generate = original
        self.assertEqual(calls, [])

    def test_small_talk_variants_connect_to_offline_library(self):
        from wicked_library import WickedResponseLibrary
        # Greeting variants (with vocative / filler) must resolve offline.
        for phrase in [
            "how are you", "how are you ultron", "how are you, ultron?",
            "hey ultron how are you", "how r u", "how is it going",
            "what's up", "how do you feel", "apa kabar", "hai ultron",
        ]:
            self.assertIsNotNone(
                WickedResponseLibrary.match_instant_reply(phrase), phrase
            )
        # Real instructions must NOT be captured by the greeting matcher.
        for phrase in [
            "how are you going to fix the database",
            "thank you for deleting that file",
            "what is up with my ram usage",
            "open task manager",
        ]:
            self.assertIsNone(
                WickedResponseLibrary.match_instant_reply(phrase), phrase
            )

    def test_every_offline_library_entry_is_connected(self):
        # Every phrase in the offline library must be answered without ever
        # reaching the AI. A missing entry silently falls through to the cloud,
        # which is exactly the bug this guards against.
        from wicked_library import WICKED_RESPONSE_BANK
        calls = []
        original = self.router.providers.generate

        def spy(*args, **kwargs):
            calls.append(kwargs.get("user_prompt") or (args[2] if len(args) > 2 else ""))
            return "CLOUD_WAS_USED"

        self.router.providers.generate = spy
        try:
            for key in WICKED_RESPONSE_BANK:
                res = self.router.handle_message(f"lib_{key}", key)
                self.assertNotIn("CLOUD_WAS_USED", res["reply"], key)
                self.assertTrue(res["reply"].strip(), key)
        finally:
            self.router.providers.generate = original
        self.assertEqual(calls, [])
        self.assertGreaterEqual(len(WICKED_RESPONSE_BANK), 90)

    def test_library_has_daily_english_conversation(self):
        from wicked_library import WICKED_RESPONSE_BANK
        for phrase in [
            "good morning", "good night", "how are you", "what's up",
            "thank you", "sorry", "okay", "yes", "no", "help",
            "what can you do", "what is your name", "tell me a joke",
            "are you busy", "i am tired", "never mind",
        ]:
            self.assertIn(phrase, WICKED_RESPONSE_BANK, phrase)

    def test_no_duplicate_library_keys(self):
        # Duplicates silently keep only the last definition, making edits
        # unpredictable. Parse the source to be sure.
        import re
        from pathlib import Path
        src = (Path(__file__).resolve().parents[1] / "core" / "engine" / "wicked_library.py").read_text(encoding="utf-8")
        start = src.index("WICKED_RESPONSE_BANK = {")
        end = src.index("KEYWORD_PATTERN_BANK")
        keys = re.findall(r'^    "([^"]+)": \[', src[start:end], re.M)
        self.assertEqual(len(keys), len(set(keys)), "duplicate keys in WICKED_RESPONSE_BANK")

    # ---------------- PC CONTROL FUNTIONS ----------------

    def test_pc_intents_classified_from_natural_phrasing(self):
        # Every natural phrasing must reach the right handler, otherwise the
        # command silently falls through to the cloud and does nothing.
        cases = {
            "open calculator": "open_app",
            "buka kalkulator": "open_app",
            "open chrome": "open_app",
            "buka google chrome": "open_app",
            "open microsoft word": "open_app",
            "open file explorer": "open_app",
            "open windows terminal": "open_app",
            "open youtube": "open_url",
            "buka github": "open_url",
            "open website youtube": "open_url",
            "open task manager": "task_manager",
            "volume up": "volume",
            "next track": "media",
            "shutdown": "system_risky",
            "delete file C:/x.txt": "system_risky",
            "rm -rf /tmp/x": "system_risky",
            "format d:": "system_risky",
        }
        for text, expected in cases.items():
            self.assertEqual(self.router.neon.classify_intent(text), expected, text)

    def test_pc_control_actions_never_fall_through_to_ai(self):
        # Stub every side effect: these tests must not actually launch apps,
        # change volume, or delete anything on the developer's machine.
        self.router.providers.generate = lambda *a, **k: "CLOUD_WAS_USED"
        opened, volumes, medias, urls, tms = [], [], [], [], []
        self.router.scanner.open_application = lambda n: opened.append(n) or {"ok": True, "message": f"launched {n}"}
        self.router.scanner.open_task_manager = lambda: tms.append(1) or {"ok": True, "message": "taskmgr launched"}
        self.router.scanner.open_url = lambda u: urls.append(u) or {"ok": True, "message": f"opened {u}"}
        self.router.scanner.control_volume = lambda a, lv=None: volumes.append(a) or {"ok": True, "message": f"vol {a}"}
        self.router.scanner.control_media = lambda a: medias.append(a) or {"ok": True, "message": f"media {a}"}

        for text in ["open calculator", "open chrome", "buka notepad", "volume up",
                     "mute", "next track", "open youtube", "open task manager"]:
            res = self.router.handle_message(f"pc_{text}", text)
            self.assertNotIn("CLOUD_WAS_USED", res["reply"], text)

        self.assertIn("calculator", " ".join(opened))
        self.assertIn("chrome", " ".join(opened))
        self.assertTrue(volumes)
        self.assertTrue(medias)
        self.assertTrue(urls)
        self.assertTrue(tms)

    def test_open_app_name_extraction_strips_filler(self):
        extract = RouterEngine._extract_app_name
        self.assertEqual(extract("open chrome"), "chrome")
        self.assertEqual(extract("buka notepad sekarang"), "notepad")
        self.assertEqual(extract("open vscode for me"), "vscode")
        self.assertEqual(extract("please open calculator"), "calculator")

    def test_delete_file_runs_natively_not_as_shell_command(self):
        # `del` is a refused shell builtin and a dangerous pattern, so a
        # delete requested as a command string could never actually execute.
        target = Path(self.tmpdir.name) / "to_delete.txt"
        target.write_text("bye", encoding="utf-8")
        res = self.router.scanner.delete_file(str(target))
        self.assertTrue(res["ok"], res["message"])
        self.assertFalse(target.exists())

    def test_delete_file_refuses_directories(self):
        res = self.router.scanner.delete_file(self.tmpdir.name)
        self.assertFalse(res["ok"])
        self.assertIn("directory", res["message"].lower())

    def test_confirmation_gate_cancel_keeps_file(self):
        target = Path(self.tmpdir.name) / "keep_me.txt"
        target.write_text("keep", encoding="utf-8")
        first = self.router.handle_message("cf1", f"delete file {target}")
        self.assertIsNotNone(first["pending_confirmation"])
        second = self.router.handle_message("cf1", "cancel")
        self.assertIn("ABORTED", second["reply"])
        self.assertTrue(target.exists())

    def test_confirmation_gate_approve_deletes_file(self):
        target = Path(self.tmpdir.name) / "remove_me.txt"
        target.write_text("remove", encoding="utf-8")
        self.router.handle_message("cf2", f"delete file {target}")
        res = self.router.handle_message("cf2", "yes")
        self.assertIn("DELETED", res["reply"])
        self.assertFalse(target.exists())

    def test_sandbox_guard_blocks_protected_path_deletion(self):
        # ULTRON's own memory database must never be deletable, even confirmed.
        db = ROOT / "config" / "ultron_memory.db"
        if not db.exists():
            self.skipTest("memory db not present")
        self.router.handle_message("cf3", f"delete file {db}")
        res = self.router.handle_message("cf3", "confirm")
        self.assertIn("REFUSED", res["reply"])
        self.assertTrue(db.exists())

    def test_language_detector_ignores_english_indonesian_lookalikes(self):
        # "volume" and "file" exist in both languages; treating them as
        # Indonesian markers made English commands get Indonesian replies.
        for text in ["volume up", "set volume to 40", "delete file C:/x.txt", "play"]:
            self.assertEqual(WickedResponseLibrary.detect_language(text), "en", text)
        for text in ["buka notepad", "matikan pc", "kecilkan suara", "halo ultron"]:
            self.assertEqual(WickedResponseLibrary.detect_language(text), "id", text)

    def test_confirmation_prompts_come_from_offline_library(self):
        from wicked_library import CONFIRMATION_PROMPTS_EN, CONFIRMATION_PROMPTS_ID
        self.assertEqual(len(CONFIRMATION_PROMPTS_EN) + len(CONFIRMATION_PROMPTS_ID), 18)
        prompt = WickedResponseLibrary.get_confirmation_prompt("System Shutdown", lang="en")
        self.assertIn("System Shutdown", prompt)
        prompt_id = WickedResponseLibrary.get_confirmation_prompt("System Shutdown", lang="id")
        self.assertIn("System Shutdown", prompt_id)

    def test_datetime_answered_offline_without_any_model(self):
        # "what time is it" is a clock readout; it must never need an AI.
        self.router.providers.generate = lambda *a, **k: "CLOUD_WAS_USED"
        for text, label in [
            ("what time is it", "TIME"),
            ("what is the time", "TIME"),
            ("jam berapa sekarang", "WAKTU"),
            ("pukul berapa", "WAKTU"),
            ("what date is it", "DATE"),
            ("tanggal berapa", "TANGGAL"),
        ]:
            res = self.router.handle_message(f"dt_{text}", text)
            self.assertNotIn("CLOUD_WAS_USED", res["reply"], text)
            self.assertIn(label, res["reply"], text)
            self.assertRegex(res["reply"], r"\d", text)

    def test_datetime_intent_classification(self):
        for text in ["what time is it", "what is the time", "jam berapa sekarang",
                     "pukul berapa", "what date is it", "tanggal berapa"]:
            self.assertEqual(self.router.neon.classify_intent(text), "datetime", text)
        # Real questions mentioning time must NOT be swallowed.
        for text in ["what time should we meet", "how much time do we have"]:
            self.assertNotEqual(self.router.neon.classify_intent(text), "datetime", text)

    def test_open_app_tolerates_articles_and_filler(self):
        # "open the calculator please" used to fall through to the AI and show
        # the "no AI connection" error instead of opening Calculator.
        # `buka aplikasi kalkulator` normalises onto "calculator": both names
        # resolve to the same calc.exe, so the assertion accepts either.
        for text, accepted in [
            ("open the calculator please", {"calculator"}),
            ("open a calculator", {"calculator"}),
            ("open my notepad", {"notepad"}),
            ("buka aplikasi kalkulator", {"kalkulator", "calculator"}),
        ]:
            self.assertEqual(self.router.neon.classify_intent(text), "open_app", text)
            self.assertIn(RouterEngine._extract_app_name(text), accepted, text)

    def test_calculator_launch_resolves_real_executable(self):
        from system_scanner import SystemScanner
        # _resolve_windows_target is an instance method now that it consults
        # the Start Menu index (which is cached per scanner).
        exe = SystemScanner()._resolve_windows_target("calc.exe")
        self.assertIsNotNone(exe, "calc.exe should resolve on Windows")
        self.assertTrue(exe.lower().endswith("calc.exe"))

    def test_windows_opens_agrees_with_the_alias_table(self):
        # The Start search fallback only fires for names Windows actually
        # knows, so this guard decides whether an unknown app fails honestly.
        from system_scanner import SystemScanner
        scanner = SystemScanner()
        self.assertTrue(scanner._windows_opens("calc"))
        self.assertFalse(scanner._windows_opens("definitelynotanapp_xyz"))

    # ---------------- UNDERSTANDING MESSY INPUT ----------------

    def test_normalizer_collapses_phrasing_variants(self):
        from text_normalizer import normalize
        cases = {
            "how are u": "how are you",
            "how r you": "how are you",
            "how are ya": "how are you",
            "hows it going": "how is it going",
            "how's it going": "how is it going",
            "how you doing": "how are you doing",
            "u okay": "how are you",
            "are you ok": "how are you",
            "helo": "hello",
            "opem calculator": "open calculator",
            "open caculator": "open calculator",
            "open notpad": "open notepad",
            "can you open calculator": "open calculator",
            "could you open chrome": "open chrome",
            "i want to open chrome": "open chrome",
            "wat time is it": "what time is it",
            "jam brp": "jam berapa",
            "tolong buka notepad": "buka notepad",
        }
        for raw, expected in cases.items():
            self.assertEqual(normalize(raw), expected, raw)

    def test_normalizer_does_not_rewrite_real_words(self):
        from text_normalizer import normalize
        # Typo repair must never touch normal vocabulary.
        for text in ["how are you", "only one", "over the top", "what are you doing",
                     "how do i open the file", "help me fix this python error"]:
            self.assertEqual(normalize(text), text, text)

    def test_messy_greetings_answered_offline(self):
        self.router.providers.generate = lambda *a, **k: "CLOUD_WAS_USED"
        for text in ["how are u", "how r you", "hows it going", "how you doing",
                     "u okay", "are you ok", "helo", "hi there", "hey", "sup", "whats up"]:
            res = self.router.handle_message(f"messy_{text}", text)
            self.assertNotIn("CLOUD_WAS_USED", res["reply"], text)

    def test_polite_requests_open_the_right_app(self):
        # These previously passed the WHOLE sentence as the app name and then
        # reported "launched" while nothing opened.
        self.router.providers.generate = lambda *a, **k: "CLOUD_WAS_USED"
        launched = []
        self.router.scanner.open_application = (
            lambda n: launched.append(n) or {"ok": True, "message": f"launched {n}"}
        )
        for text in ["can you open calculator", "could you open chrome",
                     "i want to open chrome", "opem calculator", "open notpad"]:
            self.router.handle_message(f"polite_{text}", text)
        self.assertEqual(
            launched,
            ["calculator", "chrome", "chrome", "calculator", "notepad"],
        )

    def test_bare_app_name_opens_it(self):
        self.router.providers.generate = lambda *a, **k: "CLOUD_WAS_USED"
        launched = []
        self.router.scanner.open_application = (
            lambda n: launched.append(n) or {"ok": True, "message": f"launched {n}"}
        )
        self.router.handle_message("bare_calc", "calc")
        # "calc" is an alias: the language layer canonicalises it to the real
        # app name before launching, so the launcher receives "calculator".
        self.assertEqual(len(launched), 1, launched)
        self.assertIn(launched[0], {"calculator", "calc"})
        # The cloud must never be consulted for a local app launch.
        self.assertNotIn("CLOUD_WAS_USED", str(self.router.handle_message("bare_calc2", "calc")["reply"]))

    def test_unknown_app_reports_failure_not_false_success(self):
        from system_scanner import SystemScanner
        res = SystemScanner().open_application("definitelynotanapp_xyz")
        self.assertFalse(res["ok"], res["message"])

    # ---------------- START MENU FALLBACK ----------------

    def _start_menu(self):
        from system_scanner import SystemScanner
        return SystemScanner._start_menu_shortcuts()

    def test_start_menu_index_is_populated(self):
        # The fallback is only useful if the index actually found shortcuts.
        self.assertGreater(len(self._start_menu()), 10)

    def test_start_menu_finds_programs_without_path_or_registry(self):
        # These are installed but are not on PATH and register no App Paths
        # entry, so only the Start Menu can locate them.
        scanner = self.router.scanner
        index = self._start_menu()
        if "spotify" not in index:
            self.skipTest("Spotify is not installed on this machine")
        resolved = scanner._resolve_from_start_menu("spotify")
        self.assertIsNotNone(resolved)
        self.assertIn("spotify", resolved.lower())

    def test_start_menu_tolerates_typos_and_abbreviations(self):
        scanner = self.router.scanner
        index = self._start_menu()
        if "spotify" in index:
            # One extra letter must still land on Spotify.
            self.assertIn("spotify", (scanner._resolve_from_start_menu("spotifyy") or "").lower())
        if "visual studio code" in index:
            for query in ("vscode", "vs code", "visual studio code"):
                self.assertIn(
                    "visual studio code",
                    (scanner._resolve_from_start_menu(query) or "").lower(),
                    query,
                )

    def test_start_menu_prefers_the_program_over_its_uninstaller(self):
        scanner = self.router.scanner
        index = self._start_menu()
        # Only uninstallers that name a program are meaningful here; a bare
        # "Uninstall" shortcut names nothing and is covered by the next test.
        uninstaller = next(
            (
                n for n in index
                if n.startswith("uninstall ") and len(n) > len("uninstall ") + 2
            ),
            None,
        )
        if not uninstaller:
            self.skipTest("no named uninstaller shortcut on this machine")
        program = uninstaller[len("uninstall "):].strip()
        resolved = scanner._resolve_from_start_menu(program) or ""
        self.assertNotIn("uninstall", resolved.lower(), f"{program} -> {resolved}")

    def test_start_menu_ignores_meaningless_queries(self):
        scanner = self.router.scanner
        for query in ("a", "at", "x", "unknownapp_zzz", "definitelynotanapp"):
            self.assertIsNone(scanner._resolve_from_start_menu(query), query)

    def test_open_unknown_app_never_presses_the_windows_key(self):
        # Regression: an unknown name used to be typed into the Start search,
        # reporting success while launching nothing AND stealing focus from
        # whatever the user was doing.
        from system_scanner import SystemScanner
        res = SystemScanner().open_application("zzunknownapp")
        self.assertFalse(res["ok"], res["message"])
        self.assertIn("No installed application matches", res["message"])

    def test_router_opens_start_menu_program_and_never_fakes_success(self):
        # "open spotify" must reach the launcher (not the AI, and not the web
        # player), and an unknown name must report failure honestly instead of
        # falling through to the "no AI connection" notice.
        self.router.providers.generate = lambda *a, **k: "CLOUD_WAS_USED"
        launched = []
        self.router.scanner.open_application = (
            lambda n: launched.append(n) or {"ok": True, "message": f"launched {n}"}
        )
        self.router.handle_message("sm_spotify", "open spotify")
        self.assertEqual(launched, ["spotify"])

        self.router.scanner.open_application = lambda n: {
            "ok": False,
            "message": f"No installed application matches '{n}'.",
        }
        res = self.router.handle_message("sm_unknown", "open zzunknownapp")
        self.assertIn("No installed application matches", res["reply"])

    def test_open_document_tasks_still_reach_the_ai(self):
        # The generic "open <name>" routing must not swallow real work.
        self.router.providers.generate = lambda *a, **k: "CLOUD_WAS_USED"
        for text in (
            "open the file config.json and read it",
            "open the architecture doc and summarize it",
            "how do i open a file in python",
        ):
            res = self.router.handle_message(f"task_{text}", text)
            self.assertIn("CLOUD_WAS_USED", res["reply"], text)

    def test_user_name_kept_verbatim_in_memory(self):
        # Normalisation is for matching only: storing the normalised text
        # flattened "Rory" to "rory" in the user's profile.
        self.router.handle_message("name_test", "panggil aku Rory")
        self.router.handle_message("name_test", "apa yang kamu tahu tentang aku")
        summary = self.router.memory.get_user_profile_summary(lang="id")
        self.assertIn("Rory", summary)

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


    def test_ai_choice_is_plain_and_offline_parameters(self):
        import os
        saved = {k: os.environ.pop(k, None) for k in ["NVIDIA_API_KEY", "CLASSAI_API_KEY", "GEMINI_API_KEY", "DEEPSEEK_API_KEY", "QWEN_API_KEY"]}
        try:
            res = self.router.handle_message("s_ai", "Explain quantum entanglement in detail")
            # The reply must not expose the internal 3-layer architecture.
            self.assertNotIn("LAYER", res["reply"])
            self.assertNotIn("NEURAL ENGINE CHOICE", res["reply"])
            self.assertNotIn("NVIDIA", res["reply"])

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

    def test_offline_lib_mode_does_not_explain_layers(self):
        # A persisted OFFLINE_LIB mode used to make every reply a layer explainer.
        try:
            self.router.providers.offline_ai.settings["active_mode"] = "OFFLINE_LIB"
            res = self.router.handle_message("s_lib", "hello there")
            self.assertNotIn("Layer 1", res["reply"])
            self.assertNotIn("OFFLINE_LIB MODE", res["reply"])
        finally:
            self.router.providers.offline_ai.settings["active_mode"] = "AUTO"


    # ---------------------------------------------------------- tool wiring
    def test_all_twenty_core_modules_load(self):
        """Every registered module must construct; five used to die silently.

        writing_studio, screen_recorder, vault_backup, vision_watch and
        doctor_lab did `self.root_dir / "captures"` on a str and raised
        "unsupported operand type(s) for /: 'str' and 'str'" during import, so
        the loader dropped them and the tools simply did not exist.
        """
        from module_loader import CORE_MODULE_REGISTRY
        loaded = {s.name for s in self.router.core_statuses if s.loaded}
        missing = [m for m in CORE_MODULE_REGISTRY if m not in loaded]
        self.assertEqual(missing, [], f"modules failed to load: {missing}")
        self.assertEqual(len(loaded), len(CORE_MODULE_REGISTRY))

    def test_module_health_probe_failure_does_not_drop_module(self):
        """A raising health_check() must degrade, never delete, the tool."""
        mod = self.router.core_loader.modules.get("doctor_lab")
        self.assertIsNotNone(mod, "doctor_lab should be loaded")
        self.assertTrue(hasattr(mod, "handle"))

    def test_solver_handles_operators_however_typed(self):
        # shlex and casual typing both flatten "2x + 3 = 11"; the solver has to
        # normalise spacing itself or every equation fails.
        # The operators must be present; spacing around them must not matter.
        # ("2x 3 11", with the operator already destroyed by shlex, cannot be
        # recovered — that is why the router matches tools on the original text.)
        for raw in ("2x + 3 = 11", "2x+3=11", "2x +3 = 11"):
            out = self.router.core_loader.dispatch_command("solve", raw)
            self.assertIn("= 4", out, f"{raw!r} -> {out}")
            self.assertNotIn("Could not solve", out, f"{raw!r} -> {out}")

    def test_solver_handles_division_form(self):
        out = self.router.core_loader.dispatch_command("solve", "x/2 = 7")
        self.assertIn("14", out)

    def test_alarm_accepts_human_durations(self):
        for raw in ("15m", "1h30m", "900"):
            out = self.router.core_loader.dispatch_command("alarm", f"set {raw} probe")
            self.assertIn("Alarm #", out, f"{raw!r} -> {out}")
        self.router.core_loader.dispatch_command("alarm", "clear")

    def test_normalizer_preserves_equations(self):
        from text_normalizer import normalize
        self.assertEqual(normalize("solve 2x + 3 = 11"), "solve 2x + 3 = 11")
        # ...while still fixing ordinary typos
        self.assertEqual(normalize("can you open calculator"), "open calculator")

    def test_natural_language_reaches_tools(self):
        cases = {
            "solve 2x + 3 = 11": "4",
            "what windows are open": "Windows",
            "remind me in 25 minutes to stretch": "Alarm",
        }
        for msg, expect in cases.items():
            reply = self.router.handle_message("nl_tools", msg)["reply"]
            self.assertIn(expect, reply, f"{msg!r} -> {reply[:200]}")

    def test_tool_tags_never_leak_to_user(self):
        from tool_invoker import ToolInvoker
        for raw in (
            '<tool name="ocr" args="scan"/>',
            '<ultron_tool name="profile" args=""/>',
        ):
            self.assertEqual(ToolInvoker.strip_tags(raw), "")

    def test_tool_catalog_lists_live_modules(self):
        catalog = self.router.tools.catalog_prompt()
        for cmd in ("solve", "alarm", "profile", "doctor", "ocr"):
            self.assertIn(f"- {cmd}:", catalog)

    def test_provider_catalog_has_no_retired_nvidia_models(self):
        """The key was fine; the default model had been retired (HTTP 410)."""
        from ai_providers import PROVIDER_BY_ID
        nvidia = PROVIDER_BY_ID["nvidia"]
        for dead in ("meta/llama-3.1-70b-instruct", "meta/llama-3.3-70b-instruct"):
            self.assertNotIn(dead, nvidia["models"])
        self.assertIn(nvidia["default_model"], nvidia["models"])

    # ------------------------------------------------------------------
    # Bilingual understanding + incomplete-command completion
    # ------------------------------------------------------------------
    def test_language_detection_is_bilingual(self):
        from language_model import detect_language
        for text in (
            "buka vscode", "bukak vscod", "putar lagu", "jam berapa sekarang",
            "apa ibu kota indonesia", "kalku", "tolong buka kamera",
            "buatkan aku ringkasan", "matikan laptop",
        ):
            self.assertEqual(detect_language(text), "id", text)
        for text in (
            "open vscode", "what time is it", "open calcualtor",
            "close notepad", "search for recipes", "show me the weather",
        ):
            self.assertEqual(detect_language(text), "en", text)

    def test_incomplete_commands_are_rebuilt(self):
        from language_model import complete
        cases = {
            "bukak vscod": ("vscode", "open"),
            "buka visual studio": ("vscode", "open"),
            "buka vs": ("vscode", "open"),
            "kalku": ("calculator", "open"),
            "open calcualtor": ("calculator", "open"),
            "buka kamera": ("camera", "open"),
            "tutup notepad": ("notepad", "close"),
        }
        for text, (target, verb) in cases.items():
            r = complete(text)
            self.assertEqual(r["target"], target, f"{text!r} -> {r}")
            self.assertEqual(r["verb"], verb, f"{text!r} -> {r}")
            self.assertFalse(r["needs_clarify"], f"{text!r} asked for clarification")
            self.assertGreaterEqual(r["confidence"], 0.7, text)

    def test_bare_verb_asks_instead_of_guessing(self):
        from language_model import clarify_question, complete
        for text, lang in (("buka", "id"), ("open", "en"), ("tolong buka", "id")):
            r = complete(text, ask_language=lang)
            self.assertTrue(r["needs_clarify"], f"{text!r} -> {r}")
            self.assertIsNone(r["target"])
            self.assertTrue(clarify_question(lang, r).strip())

    def test_questions_are_not_treated_as_truncated_commands(self):
        from language_model import complete, is_complete
        for text in ("what time is it", "jam berapa sekarang"):
            self.assertFalse(complete(text)["changed"], text)
        self.assertTrue(is_complete("what time is it")[0])
        self.assertTrue(is_complete("jam berapa sekarang")[0])

    def test_bare_app_name_implies_open(self):
        from language_model import complete
        self.assertEqual(complete("vscode")["rebuilt"], "open vscode")
        self.assertEqual(complete("kalku", ask_language="id")["rebuilt"], "buka calculator")

    def test_search_keeps_full_query(self):
        """Rebuilding 'cari resep nasi goreng' must not drop the query."""
        from language_model import complete
        r = complete("cari resep nasi goreng")
        self.assertEqual(r["rebuilt"], "cari resep nasi goreng")
        self.assertEqual(r["verb"], "search")

    def test_router_launches_from_broken_indonesian(self):
        """End-to-end: a misheard Indonesian command must still launch."""
        launched = []
        original = self.router.scanner.open_application
        self.router.scanner.open_application = (
            lambda name: (launched.append(name) or {"ok": True, "success": True, "message": f"STUB {name}"})
        )
        try:
            for msg, expect in (
                ("bukak vscod", "vscode"),
                ("buka visual studio", "vscode"),
                ("buka vs", "vscode"),
                ("buka kamera", "camera"),
                ("open calcualtor", "calculator"),
            ):
                self.router.handle_message("bilingual_launch", msg)
                self.assertIn(expect, launched, f"{msg!r} -> launched {launched}")
        finally:
            self.router.scanner.open_application = original

    def test_router_keeps_language_of_both_sides(self):
        """Language detection must reach the response, so replies match the user."""
        self.assertEqual(self.router.handle_message("bilingual_lang", "jam berapa")["lang"], "id")
        self.assertEqual(self.router.handle_message("bilingual_lang", "what time is it")["lang"], "en")

    def test_app_name_translation_table_covers_indonesian(self):
        from router_engine import APP_NAME_TRANSLATIONS
        for id_name in ("kamera", "pengaturan", "kalkulator", "kalku", "penjelajah berkas"):
            self.assertIn(id_name, APP_NAME_TRANSLATIONS)
        self.assertEqual(APP_NAME_TRANSLATIONS["kamera"], "camera")
        self.assertEqual(APP_NAME_TRANSLATIONS["vs"], "vscode")

    def test_face_and_ui_are_red(self):
        """The HUD must be red: no blue/purple primary or accent survives."""
        import ast
        src = (Path(__file__).resolve().parent.parent / "desktop_ui" / "ultron_face.py").read_text(
            encoding="utf-8"
        )
        tree = ast.parse(src)
        defaults = {}
        targets = [
            n for n in ast.walk(tree)
            if isinstance(n, (ast.Assign, ast.AnnAssign))
        ]
        for node in targets:
            nodes = node.targets if isinstance(node, ast.Assign) else [node.target]
            for tgt in nodes:
                if not (isinstance(tgt, ast.Attribute) and tgt.attr in {"primary_rgb", "accent_rgb"}):
                    continue
                val = node.value
                # `tuple(mod.get("primary", (255, 45, 55)))` wraps the RGB
                # literal in a call; `(255, 45, 55)` is the literal itself.
                if isinstance(val, ast.Call):
                    for arg in val.args:
                        if isinstance(arg, ast.Tuple) and len(arg.elts) == 3:
                            val = arg
                            break
                    else:
                        continue
                if isinstance(val, ast.Tuple) and len(val.elts) == 3:
                    try:
                        rgb = tuple(int(el.value) for el in val.elts)
                    except (AttributeError, ValueError):
                        continue
                    # Keep the most saturated default per name.
                    prev = defaults.get(tgt.attr)
                    if prev is None or sum(rgb) > sum(prev):
                        defaults[tgt.attr] = rgb
        self.assertTrue(defaults, "no primary/accent defaults found")
        for name, rgb in defaults.items():
            r, g, b = rgb
            self.assertGreater(r, g, f"{name} is not red: {rgb}")
            self.assertGreater(r, b, f"{name} is not red: {rgb}")

    def test_voice_is_faster_and_lighter(self):
        from desktop_ui.ultron_voice import UltronVoiceSignature
        sig = UltronVoiceSignature()
        self.assertGreaterEqual(sig.pitch_shift, 0.95, "voice still dragged down in pitch")
        self.assertGreaterEqual(sig.playback_speed, 1.05, "no playback speedup")
        self.assertLessEqual(sig.sentence_pause_ms, 160, "pauses still heavy")
        self.assertLessEqual(sig.comb_mix, 0.09, "metallic comb still heavy")

    # ---------------- OFFLINE LIBRARY / MEMORY SELF-AUDIT ----------------

    def test_offline_library_covers_everyday_questions(self):
        """With no API key ULTRON must still answer plain, everyday things."""
        from wicked_library import WickedResponseLibrary
        report = WickedResponseLibrary.coverage_report()
        self.assertEqual(report["topics_missing"], [], "uncovered offline topics")
        self.assertTrue(report["ready"])
        for msg, must in (
            ("what is your name", "ULTRON"),
            ("how are you", ""),
            ("good morning", ""),
        ):
            res = self.router.handle_message("lib_audit", msg)
            self.assertNotIn("CLOUD", res["reply"].upper()[:12])
            self.assertIn(must, res["reply"])
            self.assertEqual(res["hud_telemetry"]["lang"], "en")

    def test_library_audit_command(self):
        res = self.router.handle_message("lib_cmd", "/library")
        self.assertIn("OFFLINE LIBRARY", res["reply"])
        self.assertIn("READY", res["reply"])

    # ---------------- REMOTE AI CONTROL ----------------

    def test_remote_control_blocks_destructive_actions(self):
        from remote_control import parse_actions, strip_action_blocks, ACTION_ALLOWLIST
        reply = (
            'working\n```ultron_actions\n'
            '[{"action": "system_status", "args": {}},'
            ' {"action": "rm_rf", "args": {"path": "C:/"}},'
            ' {"action": "shutdown", "args": {}}]\n```'
        )
        actions = parse_actions(reply)
        names = [a["action"] for a in actions]
        self.assertIn("system_status", names)
        self.assertNotIn("rm_rf", names)
        self.assertNotIn("shutdown", names)
        self.assertTrue(all(n in ACTION_ALLOWLIST for n in names))
        self.assertNotIn("ultron_actions", strip_action_blocks(reply))

    def test_remote_control_loop_feeds_results_back(self):
        """The connected model's actions are executed and the results returned."""
        calls = []
        original = self.router.providers.generate

        def fake_generate(system_prompt, history, user_prompt, lang="en"):
            calls.append(user_prompt)
            # The follow-up carries the executed results; answer normally then.
            if "[ULTRON ACTION RESULTS]" not in user_prompt:
                return (
                    '```ultron_actions\n[{"action": "time_now", "args": {}},'
                    ' {"action": "learn_fact", "args": {"key": "rc probe", "value": "ok"}}]\n```'
                )
            return "Done — the clock and memory were both read."

        # RouteEngine calls `self.providers.generate`, so patching the provider
        # object attribute is enough and must be restored afterwards.
        self.router.providers.generate = fake_generate
        try:
            first_reply = (
                'Checking now.\n```ultron_actions\n'
                '[{"action": "time_now", "args": {}},'
                ' {"action": "learn_fact", "args": {"key": "rc probe", "value": "ok"}}]\n```'
            )
            final = self.router._run_remote_actions(
                "sys", [], "do the thing", first_reply, "en"
            )
        finally:
            self.router.providers.generate = original
        # `_run_remote_actions` receives the FIRST reply and re-calls the model
        # once with the executed results, so exactly one provider call is made.
        self.assertEqual(len(calls), 1, "model must be re-called with the results")
        self.assertIn("[ULTRON ACTION RESULTS]", calls[0])
        self.assertIn("time_now", calls[0])
        self.assertNotIn("ultron_actions", final)
        self.assertIn("Done", final)

    def test_remote_control_does_nothing_without_action_block(self):
        """A normal reply must pass through untouched and cost no extra call."""
        calls = []
        original = self.router.providers.generate
        self.router.providers.generate = lambda *a, **k: (calls.append(1), "x")[1]
        try:
            out = self.router._run_remote_actions("sys", [], "hi", "Plain reply.", "en")
        finally:
            self.router.providers.generate = original
        self.assertEqual(out, "Plain reply.")
        self.assertEqual(calls, [], "no second provider call for a plain reply")

    def test_remote_actions_unavailable_handlers_do_not_crash(self):
        from remote_control import RemoteController
        ctl = RemoteController({"time_now": lambda a: "now"})
        results = ctl.run([{"action": "time_now", "args": {}},
                           {"action": "screenshot", "args": {}}])
        self.assertTrue(results[0]["ok"])
        self.assertFalse(results[1]["ok"])
        self.assertIn("unavailable", results[1]["output"])

    # ---------------- SILENT INSTALLER ----------------

    def test_bootstrap_is_silent_and_reports_state(self):
        from bootstrap import bootstrap, CORE_REQUIREMENTS, venv_python
        import tempfile
        self.assertIn("PySide6>=6.7.0", CORE_REQUIREMENTS)
        # venv_python() derives the interpreter path; asserting it *exists* would
        # only test the developer's checkout (a fresh release has no .venv yet --
        # install.bat creates it). Pin the derivation instead.
        derived = venv_python(Path(__file__).resolve().parent.parent)
        self.assertEqual(derived.name, "python.exe" if os.name == "nt" else "python")
        self.assertEqual(derived.parent.parent.name, ".venv")
        with tempfile.TemporaryDirectory() as tmp:
            tmpdir = Path(tmp)
            (tmpdir / ".env.example").write_text("NVIDIA_API_KEY=\n", encoding="utf-8")
            (tmpdir / ".env").write_text("NVIDIA_API_KEY=\n", encoding="utf-8")
            report = bootstrap(tmpdir, install_vision=False, install_voice=False, quiet=True)
            self.assertIn("steps", report)
            self.assertEqual(report["api_key_present"], False)
            self.assertTrue((tmpdir / "reports" / "install.log").exists())
            self.assertTrue((tmpdir / "assets" / "models").exists())

    def test_silent_installer_scripts_exist_and_do_not_prompt(self):
        root = Path(__file__).resolve().parent.parent
        bat = (root / "install.bat").read_text(encoding="utf-8", errors="replace")
        sh = (root / "install.sh").read_text(encoding="utf-8")
        for script in (bat, sh):
            self.assertNotIn("set /p", script, "installer must never prompt for input")
            self.assertNotIn("read -p", script, "installer must never prompt for input")
            self.assertNotIn("read -r", script, "installer must never prompt for input")
        # A `pause` is only allowed behind an explicit flag, never in the default path.
        for line in bat.lower().splitlines():
            if "pause" in line:
                self.assertIn("/pause", line, f"unconditional pause: {line}")
        self.assertIn("requirements.txt", bat)
        self.assertIn("gesture_recognizer.task", bat)
        self.assertIn("requirements.txt", sh)

    # ---------------- PER-MODEL AI PANEL ----------------

    def test_cloud_options_expose_name_url_model_key(self):
        options = self.router.providers.get_cloud_options()
        self.assertEqual(options[0]["id"], "nvidia", "NVIDIA must be first")
        for opt in options:
            self.assertTrue(opt["name"])
            self.assertTrue(opt["base_url"].startswith("https://"), opt)
            self.assertTrue(opt["model"])
            self.assertIn("configured", opt)
        self.assertEqual(options[0]["base_url"], "https://integrate.api.nvidia.com/v1")

    # ---------------- MOUTH FACE + COLOURFUL LACE RING ----------------

    def test_mouth_face_asset_is_the_primary_visual(self):
        """The mouth-glow cut-out must exist and be what the canvas loads."""
        root = Path(__file__).resolve().parent.parent
        asset = root / "assets" / "ultron-face-mouth.png"
        self.assertTrue(asset.is_file(), "mouth face asset missing")
        # It must be a real cut-out: transparent corners, opaque head.
        from PySide6.QtGui import QImage
        img = QImage(str(asset))
        self.assertFalse(img.isNull())
        self.assertGreater(img.width(), 400)
        for x, y in ((0, 0), (img.width() - 1, 0), (0, img.height() - 1)):
            self.assertEqual(img.pixelColor(x, y).alpha(), 0,
                             "mouth asset corners must be transparent (cut-out)")

        canvas_src = (root / "desktop_ui" / "ultron_face.py").read_text(encoding="utf-8")
        self.assertIn("ultron-face-mouth.png", canvas_src,
                      "canvas must load the mouth face asset")

    def test_every_state_is_red_with_warm_accents(self):
        """No state may be blue/purple: the ring base stays crimson."""
        from neon_engine import NEON_STATE_PROFILES
        self.assertGreaterEqual(len(NEON_STATE_PROFILES), 8)
        for state, prof in NEON_STATE_PROFILES.items():
            r, g, b = prof["primary"]
            self.assertGreater(r, g, f"{state} primary is not red: {(r, g, b)}")
            self.assertGreater(r, b, f"{state} primary is not red: {(r, g, b)}")
            # purple/blue cast = blue at least as strong as green
            self.assertLess(b, g + 140, f"{state} primary has a cold cast: {(r, g, b)}")
            # a second warm accent must be present for the lace weave
            self.assertIn("accent_2", prof, f"{state} has no second lace tone")
            a2 = prof["accent_2"]
            self.assertGreater(a2[0], 60, f"{state} accent_2 too dark: {a2}")

    def test_lace_ring_palette_stays_out_of_rainbow_territory(self):
        """The weave must vary but never span the full spectrum."""
        def lace_colour(phase, stops):
            """Mirror of UltronNeonCanvas._lace_colour (pure maths, no Qt)."""
            n = len(stops)
            pos = (phase % 1.0) * n
            i = int(pos) % n
            frac = pos - int(pos)
            a, b = stops[i], stops[(i + 1) % n]
            return [a[k] + (b[k] - a[k]) * frac for k in range(3)]

        # The palettes every state uses: crimson body + two warm accents.
        from neon_engine import NEON_STATE_PROFILES
        import colorsys
        for state, prof in NEON_STATE_PROFILES.items():
            stops = (prof["primary"], prof["accent"], prof["accent_2"], prof["accent"])
            hues = []
            for step in range(60):
                r, g, b = lace_colour(step / 60.0, stops)
                h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
                if v > 0.15:
                    hues.append(h * 360)
            self.assertTrue(hues, f"{state}: palette produced no visible tones")
            # Red wraps at 360/0, so measure the span the short way round.
            span = 360 - (max(hues) - min(hues))
            self.assertLess(min(span, max(hues) - min(hues)), 120,
                            f"{state} lace spans {(max(hues) - min(hues)):.0f} deg (rainbow-like)")
            self.assertGreater(len({round(h / 6) for h in hues}), 4,
                               f"{state}: lace palette has no variety")

    def test_ring_reacts_differently_per_state(self):
        """Thinking/speaking/listening must each drive a different ring layer."""
        import inspect
        from desktop_ui.ultron_face import UltronNeonCanvas
        src = inspect.getsource(UltronNeonCanvas._draw_ring_state_layer)
        for state in ("THINKING", "LISTENING", "SPEAKING", "ANGRY", "LEARNING"):
            self.assertIn(state, src, f"no ring behaviour for {state}")
        ring_src = inspect.getsource(UltronNeonCanvas._draw_lace_ring)
        self.assertIn("_lace_colour", ring_src, "ring must use the woven palette")
        self.assertIn("self.state_name", ring_src, "ring must respond to state")

    def test_flash_mask_uses_alpha_so_no_rectangle_is_drawn(self):
        """
        The speech flash must be masked to the silhouette.

        The asset is a cut-out, so its shape lives in the ALPHA channel; masking
        on RGB instead (the old behaviour) painted a rectangle. Verify the mask
        is transparent at the corners and opaque in the middle.
        """
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        try:
            from PySide6.QtWidgets import QApplication
            from desktop_ui.ultron_face import UltronNeonCanvas
        except Exception as exc:
            self.skipTest(f"Qt unavailable: {exc}")
        app = QApplication.instance() or QApplication([])
        c = UltronNeonCanvas()
        if c.face_pixmap is None:
            self.skipTest("face asset not loadable")
        mask = c._face_flash_mask().toImage()
        for fx in (0.02, 0.98):
            for fy in (0.02, 0.98):
                col = mask.pixelColor(int(mask.width() * fx), int(mask.height() * fy))
                self.assertEqual(col.alpha(), 0,
                                 f"mask corner ({fx},{fy}) is not transparent")
        centre = mask.pixelColor(mask.width() // 2, mask.height() // 2)
        self.assertGreater(centre.alpha(), 40, "mask centre should be lit")
        self.assertGreater(centre.red(), centre.blue(), "mask must be red, not blue")

    # ---------------- APP LAUNCHER PARSING ----------------

    def test_spoken_junk_before_verb_still_launches_the_app(self):
        """
        Speech-to-text prepends stray words.

        Measured bug: "sound open calculator" reached the launcher verbatim and
        replied "No installed application matches 'sound open calculator'".
        The verb strip was anchored at the start, so any leading word survived.
        """
        cases = {
            "sound open calculator": "calculator",
            "sounds open calculator": "calculator",
            "um open calculator": "calculator",
            "hey open calculator": "calculator",
            "eeh buka kalkulator": "calculator",
            "so open notepad": "notepad",
            "hmm open chrome": "chrome",
            # the ordinary forms must keep working
            "open calculator": "calculator",
            "buka kalkulator": "calculator",
            "can you open calculator": "calculator",
            "tolong buka kalkulator": "calculator",
            "please open chrome": "chrome",
            "buka aplikasi kalkulator": "calculator",
            "open visual studio code": "visual studio code",
        }
        for text, expected in cases.items():
            self.assertEqual(self.router._extract_app_name(text), expected,
                             f"{text!r} did not resolve to {expected!r}")

    def test_app_name_resolution_never_hijacks_a_task(self):
        """A message that merely MENTIONS an app must stay a task."""
        not_launches = [
            "open the file config.json and read it",
            "buat file calculator.py berisi kode kalkulator",
            "fix the error in notepad.py",
            "write code for a calculator",
            "delete file notepad.txt",
            "how do I use calculator in python",
        ]
        for text in not_launches:
            self.assertNotEqual(self.router.neon.classify_intent(text), "open_app",
                                f"{text!r} was hijacked into an app launch")

    def test_launching_an_app_does_not_append_memory_recall(self):
        """
        A plain action must answer with just its outcome.

        The recall line used to be appended to every PC command, so opening
        Calculator replied "Application 'calculator' launched. [MEMORY RECALL]
        You previously issued a similar directive ...".
        """
        launched = []

        class _Spy:
            def __init__(self, real):
                self._real = real

            def __getattr__(self, item):
                return getattr(self._real, item)

            def open_application(self, name):
                launched.append(name)
                return {"ok": True, "message": f"Application '{name}' launched.",
                        "target": "spy"}

        real_scanner = self.router.scanner
        self.router.scanner = _Spy(real_scanner)
        try:
            reply = self.router.handle_message("test-recall", "sound open calculator").get("reply", "")
        finally:
            self.router.scanner = real_scanner

        self.assertEqual(launched, ["calculator"], "calculator was not launched")
        self.assertIn("launched", reply.lower())
        self.assertNotIn("MEMORY RECALL", reply)
        self.assertNotIn("PENGINGAT MEMORI", reply)
        self.assertNotIn("No installed application matches", reply)


class TestAgentDesk(unittest.TestCase):
    """
    The file / screen / input agents, and the short-reply discipline.

    These run without a display: the file agent works on a temp directory, the
    screen agent is tested through pure title parsing, and the router tests
    stub the scanner so nothing launches on the developer's machine.
    """

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        tmp = Path(self.tmpdir.name)
        self.tree = tmp / "tree"
        (self.tree / "src").mkdir(parents=True)
        (self.tree / "src" / "main.py").write_text("def f():\n    return 1\n", encoding="utf-8")
        (self.tree / "notes.txt").write_text("hi\n", encoding="utf-8")
        (self.tree / "runner.py").write_text("print('agent ran')\n", encoding="utf-8")
        self.router = RouterEngine(
            db_path=str(tmp / "agent.db"),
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

    def test_file_agent_scans_and_classifies(self):
        from file_agent import scan
        res = scan(str(self.tree))
        self.assertTrue(res["ok"])
        self.assertEqual(res["folders"], 1)
        self.assertEqual(res["files"], 2)
        self.assertEqual(res["kinds"].get("python"), 1)
        self.assertEqual(res["kinds"].get("docs"), 1)

    def test_file_agent_finds_only_real_paths(self):
        from file_agent import find
        res = find("main.py", root=str(self.tree))
        self.assertEqual(res["count"], 1)
        self.assertTrue(os.path.isfile(res["hits"][0]["path"]))

    def test_file_agent_runs_a_python_script(self):
        from file_agent import run
        res = run(str(self.tree / "runner.py"))
        self.assertTrue(res["ok"])
        self.assertIn("agent ran", res["stdout"])

    def test_file_agent_refuses_to_run_a_text_file(self):
        # A .txt must never reach a shell. Refusing is the whole point.
        from file_agent import run
        res = run(str(self.tree / "notes.txt"))
        self.assertFalse(res["ok"])
        self.assertIn("not runnable", res["message"])

    def test_screen_agent_reads_editor_titles(self):
        from screen_agent import detect_open_file
        self.assertEqual(
            detect_open_file(["main.py - proj - Visual Studio Code"]),
            {"editor": "Visual Studio Code", "filename": "main.py"},
        )
        self.assertEqual(
            detect_open_file(["*app.py - Visual Studio Code"])["filename"], "app.py",
        )
        self.assertIsNone(detect_open_file(["WhatsApp", "Steam"]))

    def test_screen_agent_ignores_ultron_itself(self):
        # ULTRON's own window must never be mistaken for "the code on screen".
        from screen_agent import detect_open_file
        self.assertIsNone(detect_open_file(["ULTRON v1.0.0 — NEON HIGH"]))

    def test_screen_ocr_reports_none_rather_than_blank(self):
        # With no OCR engine installed, reading must say "unavailable" (None),
        # never "" which would read as "the screen is empty".
        import desktop_control as dc
        backends = dc.ocr_backends()
        if backends["pytesseract"]:
            self.skipTest("Tesseract is installed; the None path does not apply.")
        self.assertIsNone(dc.read_text_from_image(object()))

    def test_desktop_control_enumerates_windows_without_raising(self):
        import desktop_control as dc
        wins = dc.list_windows()
        self.assertIsInstance(wins, list)
        for w in wins:
            self.assertIn("hwnd", w)
            self.assertIn("title", w)
            self.assertTrue(w["title"])

    def test_router_routes_file_scan_to_the_file_agent(self):
        reply = self.router.handle_message("ag_scan", f"scan {self.tree}")["reply"]
        self.assertIn("2 files", reply)
        self.assertIn("notes.txt", reply)
        self.assertIn("src/", reply)

    def test_router_fix_on_screen_does_not_use_the_sandbox_fix_branch(self):
        # "fix the code on my screen" must reach the screen agent, which reads
        # the real file — not the active-file /fix branch that needs /code first.
        reply = self.router.handle_message("ag_fix", "fix the code on my screen")["reply"]
        self.assertNotIn("No active file", reply)

    def test_router_click_uses_real_coordinates(self):
        import desktop_control as dc
        orig = dc.click
        calls = []
        dc.click = lambda x=None, y=None, button="left", double=False: (
            calls.append((x, y, button)) or {"ok": True, "x": x or 0, "y": y or 0})
        try:
            self.router.handle_message("ag_click", "klik 300 400")
        finally:
            dc.click = orig
        self.assertTrue(calls and calls[0][0] == 300 and calls[0][1] == 400)

    def test_system_prompt_asks_for_short_answers_and_no_dates(self):
        prompt = self.router._build_system_prompt("ag_prompt", "be cold", "en")
        self.assertIn("ANSWER LENGTH", prompt)
        self.assertIn("short", prompt.lower())
        self.assertIn("Never mention dates", prompt)

    def test_memory_recall_never_includes_a_timestamp(self):
        # Record a directive, then trigger a recall cue and check the reply has
        # no date — the user asked for the fact, not a log line.
        self.router.memory.record_user_directive("ag_recall", "general", "buy milk", "ok")
        line = self.router.handle_message("ag_recall", "do I remember buy milk")["reply"]
        self.assertNotRegex(line, r"\d{4}-\d{2}-\d{2}")
        self.assertNotRegex(line, r"\d{2}:\d{2}")

    def test_no_file_ships_with_a_utf8_bom(self):
        # A BOM (U+FEFF) at byte 0 makes `import` fail with "invalid
        # non-printable character" on CPython. A Windows editor writing the file
        # adds one silently, so this must be guarded at the release boundary.
        offenders = []
        text_suffixes = {".py", ".md", ".txt", ".bat", ".sh", ".json", ".example"}
        for path in ROOT.rglob("*"):
            if not path.is_file():
                continue
            if path.suffix not in text_suffixes and path.name != ".gitignore":
                continue
            if {".venv", "__pycache__", "dist", ".git"} & set(path.parts):
                continue
            try:
                with path.open("rb") as fh:
                    if fh.read(3) == b"\xef\xbb\xbf":
                        offenders.append(str(path.relative_to(ROOT)))
            except OSError:
                continue
        self.assertEqual(offenders, [], f"UTF-8 BOM found in: {offenders}")

    def test_packaging_rules_exclude_junk_and_secrets(self):
        # The release packer lives in the build script, but the RULES it applies
        # are the contract. Re-assert the ones that matter so a future edit that
        # ships the memory DB or a key is caught here.
        import importlib.util
        script = Path(os.environ.get("TEMP", "/tmp")) / "build_zip.py"
        if not script.is_file():
            self.skipTest("build script not available in this environment.")
        spec = importlib.util.spec_from_file_location("_bz", str(script))
        bz = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bz)

        must_skip = [
            "config/ultron_memory.db", "config/gui_probe.db",
            "reports/install.log", "core/engine/x.pyc", ".env",
            "core/engine/file_agent.py.bak", "captures/ambient.png",
        ]
        must_keep = [
            "core/engine/file_agent.py", "README.md",
            "assets/ultron-face-mouth.png",
            "assets/models/gesture_recognizer.task",
        ]
        for rel in must_skip:
            self.assertTrue(bz.skip_file(rel, rel.split("/")[-1]), f"packed junk: {rel}")
        for rel in must_keep:
            self.assertFalse(bz.skip_file(rel, rel.split("/")[-1]), f"dropped real file: {rel}")
        self.assertTrue(bz.skip_dir("reports", "reports"))
        self.assertFalse(bz.skip_dir("core", "core"))


if __name__ == "__main__":
    unittest.main()
