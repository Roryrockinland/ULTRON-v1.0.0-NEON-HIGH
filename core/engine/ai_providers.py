import os
import sys
from pathlib import Path

import requests
from typing import List, Dict, Optional, Any

from offline_ai_engine import OfflineNativeAIEngine

CLASSAI_REFERRAL_URL = "https://router.classai.id?aff=RORYPR8OJ"

# Ordered catalogue of cloud providers. NVIDIA NIM is deliberately first: it is
# the project's primary cloud brain (see ULTRON_PRIMARY_PROVIDER default), so the
# UI should present it at the top of the list rather than wherever a dict
# happens to land. `env` is the variable the key is stored in; `models` is the
# selectable list offered by the UI; `default_model` is each provider's current
# value when nothing was chosen yet.
PROVIDER_CATALOG: List[Dict[str, Any]] = [
    {
        "id": "nvidia",
        "name": "NVIDIA NIM",
        "env": "NVIDIA_API_KEY",
        "model_env": "NVIDIA_MODEL",
        # Only models still served on integrate.api.nvidia.com are listed.
        # The old llama-3.1/3.3 meta models were retired (HTTP 410 Gone), which
        # made a perfectly valid key look completely dead. These four were
        # verified live against the account; qwen4 is the default because it is
        # a plain instruct model and does not spend the whole token budget on
        # reasoning_content before writing the answer.
        "default_model": "qwen/qwen4-35b-a3b",
        "base_url": "https://integrate.api.nvidia.com/v1",
        "models": [
            "qwen/qwen4-35b-a3b",
            "nvidia/nemotron-3.5-lightning-30b-a3b",
            "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning",
            "thinkingmachines/inkling-2-mini",
        ],
    },
    {
        "id": "classai",
        "name": "ClassAI",
        "env": "CLASSAI_API_KEY",
        "model_env": "CLASSAI_MODEL",
        "default_model": "minimax-m2.7",
        "base_url": "https://router.classai.id/v1",
        "models": [
            "minimax-m2.7",
            "claude-sonnet-4.5",
            "gpt-5",
            "gemini-2.5-pro",
            "deepseek-chat",
            "qwen-plus",
        ],
    },
    {
        "id": "gemini",
        "name": "Google Gemini",
        "env": "GEMINI_API_KEY",
        "model_env": "GEMINI_MODEL",
        "default_model": "gemini-2.5-flash",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "models": [
            "gemini-2.5-flash",
            "gemini-2.5-pro",
            "gemini-2.0-flash",
            "gemini-1.5-pro",
            "gemini-1.5-flash",
        ],
    },
    {
        "id": "deepseek",
        "name": "DeepSeek",
        "env": "DEEPSEEK_API_KEY",
        "model_env": "DEEPSEEK_MODEL",
        "default_model": "deepseek-chat",
        "base_url": "https://api.deepseek.com/v1",
        "models": ["deepseek-chat", "deepseek-reasoner"],
    },
    {
        "id": "qwen",
        "name": "Qwen (DashScope)",
        "env": "QWEN_API_KEY",
        "model_env": "QWEN_MODEL",
        "default_model": "qwen-plus",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "models": ["qwen-plus", "qwen-max", "qwen-turbo", "qwen2.5-72b-instruct"],
    },
]

PROVIDER_BY_ID: Dict[str, Dict[str, Any]] = {p["id"]: p for p in PROVIDER_CATALOG}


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
        self.selected_cloud = None
        self.selected_model = None
        self.last_provider_used = "OFFLINE_LIB"
        # Project .env next to core/engine/ai_providers.py's repository root;
        # `main.py` loads this same file at startup.
        self.env_path = Path(__file__).resolve().parent.parent.parent / ".env"
        # Populated with the concrete reason the last cloud call produced no
        # text (HTTP status, bad model, network error). Kept for diagnostics so
        # a broken key is distinguishable from a working key on a retired model.
        self.last_error: str = ""
        self.refresh_env()

    def refresh_env(self) -> None:
        self.nvidia_key = os.getenv("NVIDIA_API_KEY", "").strip()
        self.nvidia_url = os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1").strip().rstrip("/")
        self.nvidia_model = os.getenv("NVIDIA_MODEL", "qwen/qwen4-35b-a3b").strip()

        self.classai_key = os.getenv("CLASSAI_API_KEY", "").strip()
        self.classai_url = os.getenv("CLASSAI_BASE_URL", "https://router.classai.id/v1").strip().rstrip("/")
        self.classai_model = os.getenv("CLASSAI_MODEL", "minimax-m2.7").strip()

        self.gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        self.gemini_model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
        self.primary_cloud = os.getenv("ULTRON_PRIMARY_PROVIDER", "nvidia").strip().lower()
        self.deepseek_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
        self.deepseek_model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat").strip()
        self.qwen_key = os.getenv("QWEN_API_KEY", "").strip()
        self.qwen_model = os.getenv("QWEN_MODEL", "qwen-plus").strip()
        if self.selected_cloud and self.selected_model:
            setattr(self, f"{self.selected_cloud}_model", self.selected_model)

    def save_cloud_key(self, provider: str, api_key: str) -> None:
        """Store an API key for `provider` in the project `.env` and the process.

        The key is written to `.env` (which `main.py` already loads at startup)
        and applied to ``os.environ`` so the current session picks it up without
        a restart. An empty `api_key` clears the stored key. The key is never
        returned anywhere — callers can only learn whether one is configured.
        """
        entry = PROVIDER_BY_ID.get(provider)
        if not entry:
            raise ValueError(f"Unknown provider: {provider}")
        api_key = (api_key or "").strip()
        if "\n" in api_key or "\r" in api_key:
            raise ValueError("API key must be a single line.")

        env_path = self.env_path
        try:
            from dotenv import set_key

            env_path.parent.mkdir(parents=True, exist_ok=True)
            env_path.touch(exist_ok=True)
            set_key(str(env_path), entry["env"], api_key)
        except Exception as exc:
            # The process environment is still updated so this session works,
            # but the caller deserves to know the key will not survive a
            # restart. Swallowing this silently is how "I entered my key" ends
            # up as "my key does not work" after every reload.
            print(f"[AI] could not persist key to {env_path}: {exc}", file=sys.stderr)
            self.last_error = f"key not saved to .env: {exc}"

        if api_key:
            os.environ[entry["env"]] = api_key
        else:
            os.environ.pop(entry["env"], None)
        self.refresh_env()

    def get_cloud_options(self) -> List[Dict[str, Any]]:
        self.refresh_env()
        options = []
        for entry in PROVIDER_CATALOG:
            model = getattr(self, f"{entry['id']}_model", "") or entry["default_model"]
            options.append({
                "id": entry["id"],
                "name": entry["name"],
                "env": entry["env"],
                "configured": bool(getattr(self, f"{entry['id']}_key", "")),
                "model": model,
                "models": list(entry["models"]),
                # Surfaced in the UI so the user can see the actual endpoint
                # each provider will call, including env overrides.
                "base_url": self.base_url_for(entry["id"]),
            })
        return options

    def base_url_for(self, provider: str) -> str:
        """The endpoint this provider actually uses, honouring .env overrides."""
        key = f"{str(provider).lower()}_url"
        return str(getattr(self, key, "") or PROVIDER_BY_ID.get(provider, {}).get("base_url", "") or "")

    def select_cloud(self, provider: str, model: str) -> None:
        options = {option["id"]: option for option in self.get_cloud_options()}
        model = model.strip()
        if provider not in options or not model or len(model) > 200 or any(c.isspace() for c in model):
            raise ValueError("Choose a provider and enter a valid model ID without spaces.")
        if not options[provider]["configured"]:
            raise ValueError("That provider has no API key configured. Add its key in the UI or .env first.")
        self.selected_cloud, self.selected_model = provider, model
        self.offline_ai.settings["active_mode"] = "ONLINE_AI"

    def get_active_provider_info(self) -> Dict[str, Any]:
        self.refresh_env()
        configured_cloud = []
        for entry in PROVIDER_CATALOG:
            if getattr(self, f"{entry['id']}_key", ""):
                model = getattr(self, f"{entry['id']}_model", "") or entry["default_model"]
                configured_cloud.append(f"{entry['name']} ({model})")

        if self.selected_cloud:
            selected = next(o for o in self.get_cloud_options() if o["id"] == self.selected_cloud)
            configured_cloud = ([f"{selected['name']} ({selected['model']})"] if selected['configured'] else [])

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
            "selected_cloud": self.selected_cloud,
            "selected_model": self.selected_model,
            "cloud_options": self.get_cloud_options(),
            "has_cloud_provider": len(configured_cloud) > 0,
            "configured_providers": configured_cloud,
            "offline_ai": off_st,
            "primary_provider": primary,
            "classai_referral": CLASSAI_REFERRAL_URL,
            "last_used": self.last_provider_used,
            "needs_ai_choice": (not off_st["ready_to_infer"]) and (len(configured_cloud) == 0),
        }

    def _build_ai_choice_prompt(self, lang: str = "en") -> str:
        """Reply used when nothing at all could answer.

        This used to be a layer-by-layer setup explainer, which leaked into
        normal conversation and read like the system talking about itself.
        The user just needs a plain, in-character sentence; setup hints stay in
        `/ai_mode`, `/status` and the HUD, where they are actually requested.
        """
        if lang == "id":
            return "Saya belum bisa memproses itu sekarang. Pastikan model atau koneksi AI sudah aktif, lalu coba lagi."
        return "I can't process that right now. Make sure a model or AI connection is active, then try again."

    def _try_offline_ai(self, system_prompt: str, history: List[Dict[str, str]], user_prompt: str) -> Optional[str]:
        if not self.offline_ai.get_status()["ready_to_infer"]:
            return None
        res = self.offline_ai.generate(system_prompt, history, user_prompt)
        if res:
            self.last_provider_used = f"OFFLINE_AI/{self.offline_ai.settings['selected_model_file']}"
            return res
        return None

    def _try_online_ai(self, system_prompt: str, history: List[Dict[str, str]], user_prompt: str) -> Optional[str]:
        if self.selected_cloud:
            provider = self.selected_cloud
            if not getattr(self, f"{provider}_key"):
                self.last_error = f"{provider}: no API key configured"
                return None
            if provider == "gemini":
                res = self._call_gemini(system_prompt, history, user_prompt)
            else:
                urls = {"nvidia": f"{self.nvidia_url}/chat/completions",
                        "classai": f"{self.classai_url}/chat/completions",
                        "deepseek": "https://api.deepseek.com/chat/completions",
                        "qwen": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions"}
                url = urls.get(provider)
                if not url:
                    self.last_error = f"{provider}: unsupported provider id"
                    return None
                res = self._call_openai_compatible(url=url, api_key=getattr(self, f"{provider}_key"),
                    model=self.selected_model, system_prompt=system_prompt, history=history, user_prompt=user_prompt)
            if res:
                self.last_provider_used = f"ONLINE_AI/{provider}-{self.selected_model}"
            return res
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
                model=self.deepseek_model,
                system_prompt=system_prompt,
                history=history,
                user_prompt=user_prompt,
            )
            if res:
                self.last_provider_used = f"ONLINE_AI/DeepSeek-{self.deepseek_model}"
                return res

        if self.qwen_key:
            res = self._call_openai_compatible(
                url="https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions",
                api_key=self.qwen_key,
                model=self.qwen_model,
                system_prompt=system_prompt,
                history=history,
                user_prompt=user_prompt,
            )
            if res:
                self.last_provider_used = f"ONLINE_AI/Qwen-{self.qwen_model}"
                return res

        return None

    def generate(self, system_prompt: str, history: List[Dict[str, str]], user_prompt: str, lang: str = "en") -> str:
        self.refresh_env()
        mode = self.offline_ai.settings.get("active_mode", "AUTO").upper()

        # AUTO is the product's single, silent behaviour: answer from the local
        # library first, and only reach for the network when that has nothing.
        # A per-mode "you are locked to layer N" reply used to leak into normal
        # conversation, so those modes are simply treated as AUTO.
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

        # AUTO: local first, network only when the local path has nothing.
        # The offline *library* answers earlier in the router, so this is the
        # deeper fallback chain: local GGUF model, then a configured cloud key.
        res = self._try_offline_ai(system_prompt, history, user_prompt) or self._try_online_ai(
            system_prompt, history, user_prompt
        )

        if res:
            return res

        self.last_provider_used = "NEEDS_AI_CHOICE"
        return self._build_ai_choice_prompt(lang=lang)

    def _call_gemini(self, system_prompt: str, history: List[Dict[str, str]], user_prompt: str) -> Optional[str]:
        # Send the key as a header, not a query parameter: URLs end up in
        # proxy logs, crash traces and screen-shared consoles far more often
        # than headers do.
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.gemini_model}:generateContent"
        headers = {
            "x-goog-api-key": self.gemini_key,
            "Content-Type": "application/json",
        }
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
            resp = requests.post(url, json=payload, headers=headers, timeout=30)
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
        timeout: int = 60
    ) -> Optional[str]:
        """POST one OpenAI-shaped chat completion and return the text.

        This used to swallow every non-200 response (a retired model answering
        HTTP 410, a bad key answering 401) and simply return None. The caller
        then printed the generic "I can't process that" line, so a perfectly
        good API key looked broken with no way to tell why. Failures are now
        recorded in `self.last_error` and echoed to stderr so they are visible.
        """
        messages = [{"role": "system", "content": system_prompt}]
        for turn in history:
            messages.append({"role": "user", "content": turn["user"]})
            messages.append({"role": "assistant", "content": turn["assistant"]})
        messages.append({"role": "user", "content": user_prompt})

        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        # Reasoning-style endpoints emit a `reasoning_content` block before the
        # actual answer. Spending the whole output budget on that block leaves
        # `content` empty, which reads as a failed call. Ask for a floor that
        # leaves room for both.
        max_tokens = int(self.offline_ai.settings.get("max_tokens", 768) or 768)
        payload = {
            "model": model,
            "messages": messages,
            "temperature": float(self.offline_ai.settings.get("temperature", 0.35)),
            "max_tokens": max(max_tokens, 1024),
            "stream": False,
        }
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
        except Exception as exc:  # network / DNS / timeout
            self.last_error = f"{model}: {type(exc).__name__}: {exc}"
            print(f"[AI] request failed -> {self.last_error}", file=sys.stderr)
            return None

        if resp.status_code != 200:
            detail = ""
            try:
                detail = resp.json().get("detail") or resp.text
            except Exception:
                detail = resp.text
            self.last_error = f"{model}: HTTP {resp.status_code} - {str(detail)[:300]}"
            print(f"[AI] http error -> {self.last_error}", file=sys.stderr)
            return None

        try:
            data = resp.json()
            msg = data["choices"][0]["message"]
            content = (msg.get("content") or "").strip()
            if content:
                return content
            # Some providers put the answer only in reasoning_content when the
            # token budget was exhausted mid-thought; surface it rather than
            # pretending the call failed.
            reasoning = (msg.get("reasoning_content") or "").strip()
            if reasoning:
                self.last_error = f"{model}: empty content (reasoning only)"
                return reasoning
            self.last_error = f"{model}: empty response body"
            print(f"[AI] empty body -> {self.last_error}", file=sys.stderr)
        except Exception as exc:
            self.last_error = f"{model}: malformed JSON ({type(exc).__name__}: {exc})"
            print(f"[AI] parse error -> {self.last_error}", file=sys.stderr)
        return None
