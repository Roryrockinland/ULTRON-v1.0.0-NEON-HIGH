import os
import json
from pathlib import Path
from typing import List, Dict, Any, Optional

try:
    from llama_cpp import Llama
except ImportError:
    Llama = None

try:
    from huggingface_hub import hf_hub_download
except ImportError:
    hf_hub_download = None


# Curated GGUF Models calibrated for consumer laptops (RTX 3050 / 12GB RAM or CPU-only)
OFFLINE_MODEL_CATALOG: List[Dict[str, Any]] = [
    {
        "id": "qwen2.5-coder-1.5b",
        "name": "Qwen 2.5 Coder 1.5B (Q4_K_M — Fast & Lightweight)",
        "repo_id": "Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF",
        "filename": "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf",
        "size_approx": "~1.1 GB",
        "min_ram_gb": 4,
        "recommended_for": "Low-RAM / Fast CPU & Coding",
    },
    {
        "id": "qwen2.5-3b",
        "name": "Qwen 2.5 3B Instruct (Q4_K_M — Balanced General + ID/EN)",
        "repo_id": "Qwen/Qwen2.5-3B-Instruct-GGUF",
        "filename": "qwen2.5-3b-instruct-q4_k_m.gguf",
        "size_approx": "~2.1 GB",
        "min_ram_gb": 8,
        "recommended_for": "RTX 3050 / 8-12GB RAM Balanced",
    },
    {
        "id": "qwen2.5-coder-7b",
        "name": "Qwen 2.5 Coder 7B (Q4_K_M — Pro Coding & Architecture)",
        "repo_id": "Qwen/Qwen2.5-Coder-7B-Instruct-GGUF",
        "filename": "qwen2.5-coder-7b-instruct-q4_k_m.gguf",
        "size_approx": "~4.7 GB",
        "min_ram_gb": 12,
        "recommended_for": "RTX 3050 4GB+ / 12GB+ RAM High Precision",
    },
    {
        "id": "llama-3.2-3b",
        "name": "Llama 3.2 3B Instruct (Q4_K_M — Snappy Reasoning)",
        "repo_id": "bartowski/Llama-3.2-3B-Instruct-GGUF",
        "filename": "Llama-3.2-3B-Instruct-Q4_K_M.gguf",
        "size_approx": "~2.0 GB",
        "min_ram_gb": 8,
        "recommended_for": "General Assistant & Fast Inference",
    },
]

PARAMETER_PRESETS: Dict[str, Dict[str, Any]] = {
    "BALANCED": {
        "temperature": 0.40,
        "top_p": 0.90,
        "max_tokens": 768,
        "n_ctx": 4096,
        "n_gpu_layers": -1,
    },
    "CODING_PRECISION": {
        "temperature": 0.15,
        "top_p": 0.85,
        "max_tokens": 1536,
        "n_ctx": 4096,
        "n_gpu_layers": -1,
    },
    "CREATIVE_WICKED": {
        "temperature": 0.75,
        "top_p": 0.95,
        "max_tokens": 768,
        "n_ctx": 4096,
        "n_gpu_layers": -1,
    },
    "LOW_RAM_CPU": {
        "temperature": 0.35,
        "top_p": 0.90,
        "max_tokens": 512,
        "n_ctx": 2048,
        "n_gpu_layers": 0,
    },
}


class OfflineNativeAIEngine:
    """
    Layer 2: 100% Native Python Offline LLM Engine (Zero Ollama / Zero External Server!).
    Runs local `.gguf` models directly inside Python using `llama-cpp-python`,
    with configurable parameters (model, temperature, top_p, max_tokens, n_ctx, n_gpu_layers)
    and optional one-click GGUF model download via `huggingface_hub`.
    """

    def __init__(self, models_dir: str = "assets/models", config_path: str = "config/offline_ai_config.json"):
        self.models_dir = Path(models_dir)
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.config_path = Path(config_path)
        self.config_path.parent.mkdir(parents=True, exist_ok=True)

        self._llm_instance = None
        self._loaded_model_path: str = ""

        self.settings: Dict[str, Any] = {
            "active_mode": os.getenv("ULTRON_AI_MODE", "AUTO"),  # AUTO | OFFLINE_LIB | OFFLINE_AI | ONLINE_AI
            "selected_model_file": os.getenv("OFFLINE_GGUF_MODEL", ""),
            "preset": "BALANCED",
            "temperature": float(os.getenv("OFFLINE_TEMP", "0.40")),
            "top_p": float(os.getenv("OFFLINE_TOP_P", "0.90")),
            "max_tokens": int(os.getenv("OFFLINE_MAX_TOKENS", "768")),
            "n_ctx": int(os.getenv("OFFLINE_N_CTX", "4096")),
            "n_gpu_layers": int(os.getenv("OFFLINE_GPU_LAYERS", "-1")),
        }
        self._load_saved_settings()

    def _load_saved_settings(self) -> None:
        if self.config_path.exists():
            try:
                data = json.loads(self.config_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    self.settings.update(data)
            except Exception:
                pass

    def save_settings(self) -> None:
        try:
            self.config_path.write_text(json.dumps(self.settings, indent=2), encoding="utf-8")
        except Exception:
            pass

    def is_runtime_installed(self) -> bool:
        return Llama is not None

    def list_local_gguf_models(self) -> List[Dict[str, Any]]:
        found: List[Dict[str, Any]] = []
        for f in sorted(self.models_dir.glob("*.gguf")):
            size_mb = round(f.stat().st_size / (1024 * 1024), 1)
            found.append({
                "filename": f.name,
                "path": str(f),
                "size_mb": size_mb,
            })
        return found

    def get_catalog(self) -> List[Dict[str, Any]]:
        installed_names = {m["filename"] for m in self.list_local_gguf_models()}
        out = []
        for item in OFFLINE_MODEL_CATALOG:
            entry = dict(item)
            entry["installed"] = item["filename"] in installed_names
            out.append(entry)
        return out

    def update_parameters(
        self,
        active_mode: Optional[str] = None,
        selected_model_file: Optional[str] = None,
        preset: Optional[str] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        max_tokens: Optional[int] = None,
        n_ctx: Optional[int] = None,
        n_gpu_layers: Optional[int] = None,
    ) -> Dict[str, Any]:
        if active_mode and active_mode.upper() in {"AUTO", "OFFLINE_LIB", "OFFLINE_AI", "ONLINE_AI"}:
            self.settings["active_mode"] = active_mode.upper()
        if selected_model_file is not None:
            self.settings["selected_model_file"] = selected_model_file.strip()
        if preset and preset.upper() in PARAMETER_PRESETS:
            p = PARAMETER_PRESETS[preset.upper()]
            self.settings["preset"] = preset.upper()
            self.settings.update(p)
        if temperature is not None:
            self.settings["temperature"] = max(0.0, min(2.0, float(temperature)))
        if top_p is not None:
            self.settings["top_p"] = max(0.05, min(1.0, float(top_p)))
        if max_tokens is not None:
            self.settings["max_tokens"] = max(64, min(8192, int(max_tokens)))
        if n_ctx is not None:
            self.settings["n_ctx"] = max(512, min(32768, int(n_ctx)))
        if n_gpu_layers is not None:
            self.settings["n_gpu_layers"] = int(n_gpu_layers)

        # Unload model if context or GPU layer count changed
        self._llm_instance = None
        self._loaded_model_path = ""
        self.save_settings()
        return dict(self.settings)

    def get_status(self) -> Dict[str, Any]:
        local_models = self.list_local_gguf_models()
        selected = self.settings.get("selected_model_file", "")
        if not selected and local_models:
            selected = local_models[0]["filename"]
            self.settings["selected_model_file"] = selected
            self.save_settings()

        model_path = self.models_dir / selected if selected else None
        model_ready = bool(selected and model_path and model_path.exists())

        return {
            "active_mode": self.settings["active_mode"],
            "runtime_installed": self.is_runtime_installed(),
            "hub_installed": hf_hub_download is not None,
            "local_models": local_models,
            "selected_model_file": selected,
            "model_ready": model_ready,
            "ready_to_infer": self.is_runtime_installed() and model_ready,
            "parameters": {
                "preset": self.settings["preset"],
                "temperature": self.settings["temperature"],
                "top_p": self.settings["top_p"],
                "max_tokens": self.settings["max_tokens"],
                "n_ctx": self.settings["n_ctx"],
                "n_gpu_layers": self.settings["n_gpu_layers"],
            },
            "catalog": self.get_catalog(),
        }

    def download_catalog_model(self, model_id_or_index: str) -> Dict[str, Any]:
        if hf_hub_download is None:
            return {
                "ok": False,
                "message": "huggingface_hub is not installed. Run: pip install huggingface-hub",
            }
        target = None
        key = str(model_id_or_index).strip().lower()
        for idx, item in enumerate(OFFLINE_MODEL_CATALOG, 1):
            if key in {str(idx), item["id"].lower(), item["filename"].lower()}:
                target = item
                break
        if not target:
            return {"ok": False, "message": f"Unknown catalog model '{model_id_or_index}'."}

        try:
            downloaded_path = hf_hub_download(
                repo_id=target["repo_id"],
                filename=target["filename"],
                local_dir=str(self.models_dir),
            )
            self.update_parameters(selected_model_file=target["filename"])
            return {
                "ok": True,
                "filename": target["filename"],
                "path": str(downloaded_path),
                "message": f"Downloaded & activated offline model: {target['name']}",
            }
        except Exception as exc:
            return {"ok": False, "message": f"Model download error: {exc}"}

    def _ensure_loaded(self) -> Optional[str]:
        if Llama is None:
            return "llama-cpp-python is not installed."
        st = self.get_status()
        if not st["model_ready"]:
            return "No local .gguf model file found inside assets/models/."
        target_path = str((self.models_dir / st["selected_model_file"]).resolve())
        if self._llm_instance is not None and self._loaded_model_path == target_path:
            return None
        try:
            self._llm_instance = Llama(
                model_path=target_path,
                n_ctx=int(self.settings["n_ctx"]),
                n_gpu_layers=int(self.settings["n_gpu_layers"]),
                verbose=False,
            )
            self._loaded_model_path = target_path
            return None
        except Exception as exc:
            self._llm_instance = None
            return f"Failed to load GGUF model: {exc}"

    def generate(self, system_prompt: str, history: List[Dict[str, str]], user_prompt: str) -> Optional[str]:
        err = self._ensure_loaded()
        if err or self._llm_instance is None:
            return None

        messages = [{"role": "system", "content": system_prompt}]
        for turn in history:
            messages.append({"role": "user", "content": turn["user"]})
            messages.append({"role": "assistant", "content": turn["assistant"]})
        messages.append({"role": "user", "content": user_prompt})

        try:
            out = self._llm_instance.create_chat_completion(
                messages=messages,
                temperature=float(self.settings["temperature"]),
                top_p=float(self.settings["top_p"]),
                max_tokens=int(self.settings["max_tokens"]),
            )
            return out["choices"][0]["message"]["content"]
        except Exception:
            return None
