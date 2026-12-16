import re
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple


# NEON HIGH State Priority Order (ONLINE replaces IDLE)
STATE_PRIORITY = [
    "LOCKDOWN",
    "LEARNING",
    "SCANNING",
    "SPEAKING",
    "THINKING",
    "LISTENING",
    "ANGRY",
    "IRRITATED",
    "ONLINE",
]

# NEON HIGH Visual Palette & Kinetic Modulator Matrix
NEON_STATE_PROFILES: Dict[str, Dict[str, Any]] = {
    "ONLINE": {
        "primary": (168, 85, 247),      # Neon Purple
        "accent": (56, 189, 248),       # Electric Cyan
        "glow": 0.78,
        "ring_speed": 1.0,
        "glitch": 0.03,
        "brow_angle": 6.0,
        "pulse_hz": 0.45,
        "label": "ONLINE // NEON HIGH",
    },
    "LISTENING": {
        "primary": (34, 211, 238),      # Pure Cyan
        "accent": (129, 140, 248),      # Indigo Glow
        "glow": 0.95,
        "ring_speed": 1.85,
        "glitch": 0.02,
        "brow_angle": 2.0,
        "pulse_hz": 1.15,
        "label": "LISTENING // AUDIO LOCK",
    },
    "THINKING": {
        "primary": (99, 102, 241),      # Deep Violet-Blue
        "accent": (192, 132, 252),      # Bright Orchid
        "glow": 0.92,
        "ring_speed": 2.8,
        "glitch": 0.08,
        "brow_angle": 9.0,
        "pulse_hz": 1.8,
        "label": "THINKING // NEURAL SYNTH",
    },
    "SPEAKING": {
        "primary": (192, 38, 211),      # Vivid Magenta-Purple
        "accent": (34, 211, 238),       # Cyan Harmonics
        "glow": 1.0,
        "ring_speed": 1.65,
        "glitch": 0.04,
        "brow_angle": 7.0,
        "pulse_hz": 2.4,
        "label": "SPEAKING // VOICE MATRIX",
    },
    "LEARNING": {
        "primary": (250, 204, 21),      # Cyber Gold
        "accent": (34, 211, 238),       # Cyan Data Stream
        "glow": 1.0,
        "ring_speed": 2.4,
        "glitch": 0.05,
        "brow_angle": 4.0,
        "pulse_hz": 1.6,
        "label": "LEARNING // CORE MEMORY SYNC",
    },
    "SCANNING": {
        "primary": (16, 185, 129),      # Emerald Radar
        "accent": (34, 211, 238),       # Cyan Sweep
        "glow": 0.95,
        "ring_speed": 2.2,
        "glitch": 0.06,
        "brow_angle": 10.0,
        "pulse_hz": 1.5,
        "label": "SCANNING // THREAT SENTRY",
    },
    "IRRITATED": {
        "primary": (245, 158, 11),      # Warning Amber
        "accent": (251, 113, 133),      # Rose Spark
        "glow": 0.90,
        "ring_speed": 1.9,
        "glitch": 0.18,
        "brow_angle": 15.0,
        "pulse_hz": 1.7,
        "label": "IRRITATED // SARCASM ELEVATED",
    },
    "ANGRY": {
        "primary": (239, 68, 68),       # Crimson Red
        "accent": (249, 115, 22),       # Plasma Orange
        "glow": 1.0,
        "ring_speed": 3.1,
        "glitch": 0.32,
        "brow_angle": 22.0,
        "pulse_hz": 2.6,
        "label": "ANGRY // DIRECTIVE ENFORCEMENT",
    },
    "LOCKDOWN": {
        "primary": (153, 27, 27),       # Dark Blood Red
        "accent": (239, 68, 68),        # Alert Pulse
        "glow": 0.85,
        "ring_speed": 0.35,
        "glitch": 0.45,
        "brow_angle": 25.0,
        "pulse_hz": 0.9,
        "label": "LOCKDOWN // INPUT SEALED",
    },
}


class NeonEngine:
    """
    Gemini Neon Offline Core Library (NEON HIGH Preset).
    100% offline deterministic intelligence layer providing:
    1. Offline Intent Classification (0ms local NLP heuristics)
    2. Affective & Acoustic Visual Modulation (drives PySide6 60FPS Neon High HUD)
    3. Self-Learning Preference Extraction & Memory Consolidation Hygiene
    4. Voice-Ready Diagnostics & Telemetry Briefing Synthesizer
    5. First-Speech Creator Attribution Guard
    """

    def __init__(self, mode: str = "NEON_HIGH"):
        self.mode = mode.upper()
        self.first_speech_completed: bool = False

    def classify_intent(self, text: str) -> str:
        t = (text or "").lower().strip()
        if not t:
            return "empty"
        if t.startswith("/history") or re.search(r"\b(tampilkan|lihat|show|display|cek)\b.*\b(riwayat|history|perintah lama|sejarah)\b", t):
            return "history"
        if re.search(r"\b(task\s*manager|taskmgr)\b", t):
            return "task_manager"
        if re.search(r"\b(volume|suara|mute|unmute|bisukan|kecilkan|besarkan|keraskan)\b", t):
            return "volume"
        if re.search(r"\b(play|pause|jeda|putar|next track|prev track|lagu selanjutnya|lagu sebelumnya|media)\b", t):
            return "media"
        if re.search(r"https?://|\b(buka\s+website|open\s+website|open\s+link|buka\s+link|buka\s+youtube|open\s+youtube|buka\s+github|open\s+github|buka\s+google)\b", t):
            return "open_url"
        if re.search(r"\b(buka|open|jalankan|launch|start)\b\s+(vscode|vs code|notepad|calc|kalkulator|cmd|terminal|powershell|explorer|chrome|edge|spotify|discord|paint|word|excel|browser)\b", t):
            return "open_app"
        if t.startswith(("/code", "/revise", "/undo", "/redo", "/open_vscode")) or re.search(r"\b(coding|ngoding|buatkan kode|write code|create file|buat file|revisi kode|undo kode|redo kode)\b", t):
            return "coding"
        if t.startswith("/smarthome") or re.search(r"\b(lampu|light|lights|bluetooth|hdmi|cast|smart\s*home|tv)\b", t):
            return "smarthome"
        if t.startswith("/scan") or re.search(r"\b(scan malware|virus scan|pindai malware|cek keamanan)\b", t):
            return "scan"
        if t.startswith("/research") or re.search(r"\b(deep research|riset mendalam)\b", t):
            return "research"
        if re.search(r"\b(shutdown|matikan pc|matikan komputer|restart|reboot|hapus file|delete file|remove file|format disk)\b", t):
            return "system_risky"
        if re.search(r"\b(cpu|ram|spec|spesifikasi|telemetry|telemetri|diagnostik|diagnostics|kesehatan pc)\b", t):
            return "diagnostics"
        if re.search(r"\b(ingat|remember|pernah|dulu|sebelumnya|kesukaan|preferensi|suka)\b", t):
            return "memory_recall"
        return "general"

    def resolve_state(
        self,
        irritation_level: int = 0,
        is_speaking: bool = False,
        is_thinking: bool = False,
        is_listening: bool = False,
        is_scanning: bool = False,
        is_learning: bool = False,
    ) -> str:
        if irritation_level >= 3:
            return "LOCKDOWN"
        if is_learning:
            return "LEARNING"
        if is_scanning:
            return "SCANNING"
        if is_speaking:
            return "SPEAKING"
        if is_thinking:
            return "THINKING"
        if is_listening:
            return "LISTENING"
        if irritation_level == 2:
            return "ANGRY"
        if irritation_level == 1:
            return "IRRITATED"
        return "ONLINE"

    def get_visual_modulation(self, state: str, scoff: bool = False) -> Dict[str, Any]:
        profile = dict(NEON_STATE_PROFILES.get(state.upper(), NEON_STATE_PROFILES["ONLINE"]))
        if self.mode == "NEON_HIGH":
            profile["glow"] = min(1.0, profile["glow"] * 1.08)
            profile["particles"] = 72
            profile["bloom_layers"] = 3
        else:
            profile["particles"] = 32
            profile["bloom_layers"] = 1
        profile["scoff"] = scoff
        profile["state"] = state.upper()
        return profile

    def extract_preferences(self, text: str, detected_lang: str) -> List[Tuple[str, str]]:
        prefs: List[Tuple[str, str]] = []
        t = (text or "").lower()

        prefs.append(("language", "Indonesian" if detected_lang == "id" else "US English"))

        explicit_patterns = [
            r"(?:i like|i love|i prefer|my favorite is)\s+([a-z0-9\s\.\-\+#]{2,40})",
            r"(?:saya suka|aku suka|gue suka|lebih suka|favorit saya)\s+([a-z0-9\s\.\-\+#]{2,40})",
        ]
        for pat in explicit_patterns:
            m = re.search(pat, t)
            if m:
                val = m.group(1).strip(" .,!?")
                if len(val) >= 2:
                    prefs.append(("explicit_like", val[:60]))

        tech_map = {
            "python": "Python",
            "three.js": "Three.js",
            "react": "React",
            "javascript": "JavaScript",
            "typescript": "TypeScript",
            "html": "HTML5",
            "vscode": "VS Code",
            "vs code": "VS Code",
            "kotlin": "Kotlin",
            "blender": "3D / BIM",
            "rab": "RAB / Architecture",
            "ollama": "Local Ollama",
            "classai": "ClassAI",
        }
        for token, label in tech_map.items():
            if token in t:
                prefs.append(("tech_interest", label))

        return prefs

    def curate_memory_entry(self, category: str, trigger: str, solution: str) -> Optional[Tuple[str, str, str]]:
        clean_t = re.sub(r"\s+", " ", (trigger or "").strip())
        clean_s = re.sub(r"\s+", " ", (solution or "").strip())
        if len(clean_t) < 3 or len(clean_s) < 4:
            return None
        clean_c = category.strip().lower() if category else "rule"
        if clean_c not in {"command", "fix", "rule", "preference", "system"}:
            clean_c = "rule"
        return clean_c, clean_t[:180], clean_s[:480]

    def build_voice_telemetry_digest(self, telemetry: Dict[str, Any], scan_status: Dict[str, Any], lang: str = "en") -> str:
        cpu = telemetry.get("cpu_usage_percent", 0)
        ram = telemetry.get("ram_usage_percent", 0)
        tier = telemetry.get("hardware_tier", "HIGH")
        os_name = telemetry.get("os", "Local OS")
        threats = scan_status.get("findings_count", 0)
        if lang == "id":
            return (
                f"Diagnostik sistem: {os_name}, CPU {cpu} persen, RAM {ram} persen, "
                f"tier {tier}. Ancaman terdeteksi: {threats}."
            )
        return (
            f"System diagnostics: {os_name}, CPU at {cpu} percent, RAM at {ram} percent, "
            f"tier {tier}. Threats flagged: {threats}."
        )

    def compose_first_speech(self, greeting_text: str, signoff_text: str) -> Dict[str, Any]:
        if not self.first_speech_completed:
            self.first_speech_completed = True
            return {
                "full_speech": f"{greeting_text} {signoff_text}",
                "greeting": greeting_text,
                "creator_signoff": signoff_text,
                "includes_signoff": True,
                "timestamp": datetime.now().strftime("%H:%M:%S"),
            }
        return {
            "full_speech": greeting_text,
            "greeting": greeting_text,
            "creator_signoff": "",
            "includes_signoff": False,
            "timestamp": datetime.now().strftime("%H:%M:%S"),
        }
