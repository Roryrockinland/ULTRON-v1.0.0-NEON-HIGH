import os
import requests
from typing import List, Dict, Optional, Any

from offline_ai_engine import OfflineNativeAIEngine

CLASSAI_REFERRAL_URL = "https://router.classai.id?aff=RORYPR8OJ"


class AIProviderRouter:
    """
    ULTRON v1.0.0 — 3-Layer Hybrid Intelligence Router (Zero-Ollama Native Support!):
    - Layer 1 [OFFLINE_LIB]: 0ms Zero-Token Wicked Library + Gemini Neon Offline Core (handled in RouterEngine)
    - Layer 2 [OFFLINE_AI] : Direct Native Python GGUF Inference via `llama-cpp-python` (NO Ollama required!)
    - Layer 3 [ONLINE_AI]  : Tiered Cloud APIs -> ClassAI (minimax-m2.7) -> Gemini -> DeepSeek -> Qwen

    When Layer 1 (Offline Library) is not enough for complex reasoning or coding,
    ULTRON checks `active_mode` (`AUTO`, `OFFLINE_LIB`, `OFFLINE_AI`, `ONLINE_AI`) and if neither
    Offline AI nor Online AI is configured yet, presents a clear choice to install Offline AI
    or connect an Online AI API!
    """

    def __init__(self, models_dir: str = "assets/models", config_path: str = "config/offline_ai_config.json"):
        self.offline_ai = OfflineNativeAIEngine(models_dir=models_dir, config_path=config_path)
        self.refresh_env()

    def refresh_env(self) -> None:
        self.nvidia_key = os.getenv("NVIDIA_API_KEY", "").strip()
        self.nvidia_url = os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1").strip().rstrip("/")
        self.nvidia_model = os.getenv("NVIDIA_MODEL", "meta/llama-3.1-70b-instruct").strip()

        self.classai_key = os.getenv("CLASSAI_API_KEY", "").strip()
        self.classai_url = os.getenv("CLASSAI_BASE_URL", "https://router.classai.id/v1").strip().rstrip("/")
        self.classai_model = os.getenv("CLASSAI_MODEL", "minimax-m2.7").strip()

        self.gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        self.gemini_model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
        self.primary_cloud = os.getenv("ULTRON_PRIMARY_PROVIDER", "nvidia").strip().lower()
        self.deepseek_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
        self.qwen_key = os.getenv("QWEN_API_KEY", "").strip()
        self.last_provider_used: str = "OFFLINE_LIB"

    def get_active_provider_info(self) -> Dict[str, Any]:
        self.refresh_env()
        configured_cloud = []
        if self.nvidia_key:
            configured_cloud.append(f"NVIDIA NIM ({self.nvidia_model})")
        if self.classai_key:
            configured_cloud.append(f"ClassAI ({self.classai_model})")
        if self.gemini_key:
            configured_cloud.append(f"Google Gemini ({self.gemini_model})")
        if self.deepseek_key:
            configured_cloud.append("DeepSeek (deepseek-chat)")
        if self.qwen_key:
            configured_cloud.append("Qwen (qwen-plus)")

        off_st = self.offline_ai.get_status()
        mode = off_st["active_mode"]

        if mode == "OFFLINE_LIB":
            primary = "Layer 1: Offline Library Only (0ms)"
        elif mode == "OFFLINE_AI":
            primary = (
                f"Layer 2: Offline AI ({off_st['selected_model_file']})"
                if off_st["ready_to_infer"] else "Layer 2: Offline AI (Not Installed)"
            )
        elif mode == "ONLINE_AI":
            primary = f"Layer 3: {configured_cloud[0]}" if configured_cloud else "Layer 3: Online AI (No Key)"
        else:
            if off_st["ready_to_infer"] and configured_cloud:
                primary = f"AUTO: Offline GGUF + {configured_cloud[0]}"
            elif off_st["ready_to_infer"]:
                primary = f"AUTO: Offline AI ({off_st['selected_model_file']})"
            elif configured_cloud:
                primary = f"AUTO: Online AI ({configured_cloud[0]})"
            else:
                primary = "Layer 1: Offline Library (Setup Needed for AI)"

        return {
            "active_mode": mode,
            "has_cloud_provider": len(configured_cloud) > 0,
            "configured_providers": configured_cloud,
            "offline_ai": off_st,
            "primary_provider": primary,
            "classai_referral": CLASSAI_REFERRAL_URL,
            "last_used": self.last_provider_used,
            "needs_ai_choice": (not off_st["ready_to_infer"]) and (len(configured_cloud) == 0),
        }

    def _build_ai_choice_prompt(self, lang: str = "en") -> str:
        off_st = self.offline_ai.get_status()
        rt_status = "INSTALLED" if off_st["runtime_installed"] else "NOT INSTALLED (pip install llama-cpp-python huggingface-hub)"
        mdl_status = off_st["selected_model_file"] if off_st["model_ready"] else "NO .GGUF MODEL IN assets/models/"

        if lang == "id":
            return (
                "[NEURAL ENGINE CHOICE REQUIRED]\n"
                "Perintah ini membutuhkan penalaran AI mendalam di luar kapasitas Library Offline cepat (Layer 1), "
                "tetapi belum ada Model AI Offline (Layer 2) maupun API AI Online (Layer 3) yang aktif.\n\n"
                "Pilih salah satu jalur berikut:\n"
                f"1. [LAYER 2 — AI OFFLINE LOKAL (Tanpa Ollama)]: Runtime={rt_status} | Model={mdl_status}\n"
                "   • Jalankan `/ai_install_offline` atau pilih model GGUF di panel AI Studio HUD (atau taruh file `.gguf` ke folder `assets/models/`).\n"
                "   • Atur parameter via `/ai_params temp=0.3 max_tokens=1024 gpu_layers=-1`.\n"
                f"2. [LAYER 3 — AI ONLINE CLOUD (NVIDIA NIM UTAMA)]: Isi `NVIDIA_API_KEY` di `.env` (atau fallback ClassAI {CLASSAI_REFERRAL_URL} / `GEMINI_API_KEY`).\n"
                "3. [LAYER 1 — TETAP MODE OFFLINE LIBRARY]: Ketik `/ai_mode OFFLINE_LIB` untuk hanya memakai respons instan 0ms & kontrol PC lokal."
            )
        return (
            "[NEURAL ENGINE CHOICE REQUIRED]\n"
            "This directive requires deep neural reasoning beyond the fast Offline Library (Layer 1), "
            "and neither a local Offline AI model (Layer 2) nor an Online AI API key (Layer 3) is active yet.\n\n"
            "Choose how you want ULTRON to proceed:\n"
            f"1. [LAYER 2 — NATIVE OFFLINE AI (Zero Ollama)]: Runtime={rt_status} | Model={mdl_status}\n"
            "   • Run `/ai_install_offline` or select a GGUF model in the HUD AI Studio drawer (or drop any `.gguf` file into `assets/models/`).\n"
            "   • Tune parameters via `/ai_params temp=0.3 max_tokens=1024 gpu_layers=-1`.\n"
            f"2. [LAYER 3 — ONLINE CLOUD AI (NVIDIA NIM PRIMARY)]: Set `NVIDIA_API_KEY` in `.env` (or fallback ClassAI {CLASSAI_REFERRAL_URL} / `GEMINI_API_KEY`).\n"
            "3. [LAYER 1 — STAY ON OFFLINE LIBRARY]: Run `/ai_mode OFFLINE_LIB` to operate strictly on 0ms offline responses & PC controls."
        )

    def _try_offline_ai(self, system_prompt: str, history: List[Dict[str, str]], user_prompt: str) -> Optional[str]:
        if not self.offline_ai.get_status()["ready_to_infer"]:
            return None
        res = self.offline_ai.generate(system_prompt, history, user_prompt)
        if res:
            self.last_provider_used = f"OFFLINE_AI/{self.offline_ai.settings['selected_model_file']}"
            return res
        return None

    def _try_online_ai(self, system_prompt: str, history: List[Dict[str, str]], user_prompt: str) -> Optional[str]:
        if self.primary_cloud == "gemini" and self.gemini_key:
            res = self._call_gemini(system_prompt, history, user_prompt)
            if res:
                self.last_provider_used = f"ONLINE_AI/Gemini-{self.gemini_model}"
                return res
        if self.nvidia_key:
            res = self._call_openai_compatible(
                url=f"{self.nvidia_url}/chat/completions",
                api_key=self.nvidia_key,
                model=self.nvidia_model,
                system_prompt=system_prompt,
                history=history,
                user_prompt=user_prompt,
            )
            if res:
                self.last_provider_used = f"ONLINE_AI/NVIDIA-{self.nvidia_model}"
                return res

        if self.classai_key:
            res = self._call_openai_compatible(
                url=f"{self.classai_url}/chat/completions",
                api_key=self.classai_key,
                model=self.classai_model,
                system_prompt=system_prompt,
                history=history,
                user_prompt=user_prompt,
            )
            if res:
                self.last_provider_used = f"ONLINE_AI/ClassAI-{self.classai_model}"
                return res

        if self.gemini_key:
            res = self._call_gemini(system_prompt, history, user_prompt)
            if res:
                self.last_provider_used = f"ONLINE_AI/Gemini-{self.gemini_model}"
                return res

        if self.deepseek_key:
            res = self._call_openai_compatible(
                url="https://api.deepseek.com/chat/completions",
                api_key=self.deepseek_key,
                model="deepseek-chat",
                system_prompt=system_prompt,
                history=history,
                user_prompt=user_prompt,
            )
            if res:
                self.last_provider_used = "ONLINE_AI/DeepSeek"
                return res

        if self.qwen_key:
            res = self._call_openai_compatible(
                url="https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions",
                api_key=self.qwen_key,
                model="qwen-plus",
                system_prompt=system_prompt,
                history=history,
                user_prompt=user_prompt,
            )
            if res:
                self.last_provider_used = "ONLINE_AI/Qwen"
                return res

        return None

    def generate(self, system_prompt: str, history: List[Dict[str, str]], user_prompt: str, lang: str = "en") -> str:
        self.refresh_env()
        mode = self.offline_ai.settings.get("active_mode", "AUTO").upper()

        if mode == "OFFLINE_LIB":
            self.last_provider_used = "OFFLINE_LIB_ONLY"
            if lang == "id":
                return (
                    "[OFFLINE_LIB MODE] ULTRON terkunci pada Layer 1 (Library Offline 0ms). "
                    "Gunakan `/ai_mode AUTO`, `/ai_mode OFFLINE_AI`, atau `/ai_mode ONLINE_AI` jika ingin mengaktifkan penalaran LLM."
                )
            return (
                "[OFFLINE_LIB MODE] ULTRON is locked to Layer 1 (0ms Offline Library). "
                "Switch via `/ai_mode AUTO`, `/ai_mode OFFLINE_AI`, or `/ai_mode ONLINE_AI` to enable neural LLM reasoning."
            )

        if mode == "OFFLINE_AI":
            res = self._try_offline_ai(system_prompt, history, user_prompt)
            if res:
                return res
            return self._build_ai_choice_prompt(lang=lang)

        if mode == "ONLINE_AI":
            res = self._try_online_ai(system_prompt, history, user_prompt)
            if res:
                return res
            return self._build_ai_choice_prompt(lang=lang)

        # AUTO mode: Try Online AI if configured, then Native Offline GGUF AI, or vice-versa if offline-first
        prefer_offline = os.getenv("ULTRON_PREFER_OFFLINE_AI", "true").lower() in {"1", "true", "yes"}
        if prefer_offline:
            res = self._try_offline_ai(system_prompt, history, user_prompt) or self._try_online_ai(system_prompt, history, user_prompt)
        else:
            res = self._try_online_ai(system_prompt, history, user_prompt) or self._try_offline_ai(system_prompt, history, user_prompt)

        if res:
            return res

        self.last_provider_used = "NEEDS_AI_CHOICE"
        return self._build_ai_choice_prompt(lang=lang)

    def _call_gemini(self, system_prompt: str, history: List[Dict[str, str]], user_prompt: str) -> Optional[str]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.gemini_model}:generateContent?key={self.gemini_key}"
        contents = []
        for turn in history:
            contents.append({"role": "user", "parts": [{"text": turn["user"]}]})
            contents.append({"role": "model", "parts": [{"text": turn["assistant"]}]})
        contents.append({"role": "user", "parts": [{"text": user_prompt}]})

        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
            "generationConfig": {"temperature": float(self.offline_ai.settings.get("temperature", 0.35))}
        }
        try:
            resp = requests.post(url, json=payload, timeout=30)
            if resp.status_code == 200:
                data = resp.json()
                return data["candidates"][0]["content"]["parts"][0]["text"]
        except Exception:
            pass
        return None

    def _call_openai_compatible(
        self,
        url: str,
        api_key: str,
        model: str,
        system_prompt: str,
        history: List[Dict[str, str]],
        user_prompt: str,
        timeout: int = 30
    ) -> Optional[str]:
        messages = [{"role": "system", "content": system_prompt}]
        for turn in history:
            messages.append({"role": "user", "content": turn["user"]})
            messages.append({"role": "assistant", "content": turn["assistant"]})
        messages.append({"role": "user", "content": user_prompt})

        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        payload = {
            "model": model,
            "messages": messages,
            "temperature": float(self.offline_ai.settings.get("temperature", 0.35))
        }
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
            if resp.status_code == 200:
                data = resp.json()
                return data["choices"][0]["message"]["content"]
        except Exception:
            pass
        return None
