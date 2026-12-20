import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core" / "engine"))
from ai_providers import AIProviderRouter


class ProviderSelectionTests(unittest.TestCase):
    def test_selected_provider_and_model_control_requests(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
            "NVIDIA_API_KEY": "secret-nvidia", "DEEPSEEK_API_KEY": "secret-deepseek"
        }, clear=True):
            router = AIProviderRouter(str(Path(tmp) / "models"), str(Path(tmp) / "config.json"))
            router.select_cloud("deepseek", "deepseek-reasoner")
            with patch.object(router, "_call_openai_compatible", return_value="ok") as call:
                self.assertEqual(router.generate("system", [], "hello"), "ok")
            self.assertEqual(call.call_args.kwargs["model"], "deepseek-reasoner")
            self.assertEqual(call.call_args.kwargs["api_key"], "secret-deepseek")
            self.assertIn("api.deepseek.com", call.call_args.kwargs["url"])
            self.assertNotIn("secret", repr(router.get_active_provider_info()))

    def test_selected_provider_does_not_fall_back_to_another_cloud(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
            "NVIDIA_API_KEY": "one", "CLASSAI_API_KEY": "two"
        }, clear=True):
            router = AIProviderRouter(str(Path(tmp) / "models"), str(Path(tmp) / "config.json"))
            router.select_cloud("classai", "custom-model")
            with patch.object(router, "_call_openai_compatible", return_value=None) as call:
                router.generate("system", [], "hello")
            self.assertEqual(call.call_count, 1)
            self.assertEqual(call.call_args.kwargs["model"], "custom-model")
            with self.assertRaises(ValueError):
                router.select_cloud("gemini", "model")

    def test_nvidia_is_first_and_every_provider_offers_models(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {}, clear=True):
            router = AIProviderRouter(str(Path(tmp) / "models"), str(Path(tmp) / "config.json"))
            options = router.get_cloud_options()
        self.assertEqual(options[0]["id"], "nvidia")
        self.assertEqual([o["id"] for o in options].count("nvidia"), 1)
        self.assertEqual(len(options), 5)
        for option in options:
            self.assertTrue(option["models"], f"{option['id']} has no model list")
            self.assertIn(option["model"], option["models"])
            self.assertFalse(option["configured"])

    def test_saving_a_key_enables_the_provider(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {}, clear=True):
            router = AIProviderRouter(str(Path(tmp) / "models"), str(Path(tmp) / "config.json"))
            router.env_path = Path(tmp) / ".env"
            router.save_cloud_key("nvidia", "nv-secret-123")
            env_text = (Path(tmp) / ".env").read_text(encoding="utf-8")
            self.assertIn("NVIDIA_API_KEY=", env_text)
            self.assertIn("nv-secret-123", env_text)
            info = router.get_active_provider_info()
            self.assertNotIn("nv-secret-123", repr(info))
            nvidia = next(o for o in info["cloud_options"] if o["id"] == "nvidia")
            self.assertTrue(nvidia["configured"])
            router.select_cloud("nvidia", "meta/llama-3.3-70b-instruct")
            with patch.object(router, "_call_openai_compatible", return_value="hi") as call:
                router.generate("system", [], "hello")
            self.assertEqual(call.call_args.kwargs["api_key"], "nv-secret-123")
            self.assertEqual(call.call_args.kwargs["model"], "meta/llama-3.3-70b-instruct")
            self.assertEqual(router.get_active_provider_info()["selected_model"], "meta/llama-3.3-70b-instruct")

    def test_empty_key_clears_provider(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"QWEN_API_KEY": "q"}, clear=True):
            router = AIProviderRouter(str(Path(tmp) / "models"), str(Path(tmp) / "config.json"))
            router.env_path = Path(tmp) / ".env"
            router.save_cloud_key("qwen", "")
            qwen = next(o for o in router.get_cloud_options() if o["id"] == "qwen")
            self.assertFalse(qwen["configured"])
            self.assertNotIn("QWEN_API_KEY", os.environ)


if __name__ == "__main__":
    unittest.main()
