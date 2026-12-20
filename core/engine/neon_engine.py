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
    # ULTRON IS RED. Every state keeps a crimson body (primary) — the ring never
    # turns blue or purple — while `accent` and `accent_2` carry the state's
    # identity. Those two are deliberately restricted to warm, saturated tones
    # (amber, gold, ember, rose, copper, jade) so the ring reads as a rich
    # multicolour *lace on a red base*, never as a rainbow.
    "ONLINE": {
        "primary": (255, 45, 55),       # ULTRON Crimson
        "accent": (255, 150, 90),       # Warm Ember
        "accent_2": (255, 210, 120),    # Soft Gold
        "glow": 0.80,
        "ring_speed": 1.0,
        "glitch": 0.03,
        "brow_angle": 6.0,
        "pulse_hz": 0.45,
        "label": "ONLINE // NEON HIGH",
    },
    "LISTENING": {
        "primary": (255, 60, 70),       # Bright Crimson
        "accent": (255, 190, 70),       # Signal Amber
        "accent_2": (255, 120, 170),    # Rose Listening Pulse
        "glow": 0.95,
        "ring_speed": 1.85,
        "glitch": 0.02,
        "brow_angle": 2.0,
        "pulse_hz": 1.15,
        "label": "LISTENING // AUDIO LOCK",
    },
    "THINKING": {
        "primary": (245, 50, 60),       # Deep Crimson
        "accent": (255, 170, 80),       # Ember Thought
        "accent_2": (245, 196, 90),     # Gold Spark
        "glow": 0.92,
        "ring_speed": 2.8,
        "glitch": 0.08,
        "brow_angle": 9.0,
        "pulse_hz": 1.8,
        "label": "THINKING // NEURAL SYNTH",
    },
    "SPEAKING": {
        "primary": (255, 40, 50),       # Vivid ULTRON Red
        "accent": (255, 130, 140),      # Vowel Rose
        "accent_2": (255, 205, 120),    # Harmonic Gold
        "glow": 1.0,
        "ring_speed": 1.65,
        "glitch": 0.04,
        "brow_angle": 7.0,
        "pulse_hz": 2.4,
        "label": "SPEAKING // VOICE MATRIX",
    },
    "LEARNING": {
        "primary": (255, 70, 55),       # Red-Orange
        "accent": (255, 200, 90),       # Cyber Gold
        # Warm copper, not jade: a cool third tone stretched the lace palette to
        # 146 degrees of hue, which reads as a rainbow. Every accent stays warm.
        "accent_2": (255, 165, 120),    # Copper data stream
        "glow": 1.0,
        "ring_speed": 2.4,
        "glitch": 0.05,
        "brow_angle": 4.0,
        "pulse_hz": 1.6,
        "label": "LEARNING // CORE MEMORY SYNC",
    },
    "SCANNING": {
        "primary": (235, 55, 45),       # Radar Red
        "accent": (255, 180, 100),      # Copper Sweep
        "accent_2": (255, 225, 150),    # Warm scan echo
        "glow": 0.95,
        "ring_speed": 2.2,
        "glitch": 0.06,
        "brow_angle": 10.0,
        "pulse_hz": 1.5,
        "label": "SCANNING // THREAT SENTRY",
    },
    "IRRITATED": {
        "primary": (255, 80, 40),       # Warning Amber-Red
        "accent": (255, 160, 60),       # Amber
        "accent_2": (255, 110, 120),    # Rose spark
        "glow": 0.90,
        "ring_speed": 1.9,
        "glitch": 0.18,
        "brow_angle": 15.0,
        "pulse_hz": 1.7,
        "label": "IRRITATED // SARCASM ELEVATED",
    },
    "ANGRY": {
        "primary": (255, 30, 30),       # Pure Fury Red
        "accent": (255, 110, 20),       # Plasma Copper
        "accent_2": (255, 60, 70),      # Hot crimson echo
        "glow": 1.0,
        "ring_speed": 3.1,
        "glitch": 0.32,
        "brow_angle": 22.0,
        "pulse_hz": 2.6,
        "label": "ANGRY // DIRECTIVE ENFORCEMENT",
    },
    "LOCKDOWN": {
        "primary": (190, 20, 28),       # Dark Blood Red
        "accent": (255, 70, 60),        # Alert Pulse
        "accent_2": (255, 150, 60),     # Emergency amber
        "glow": 0.85,
        "ring_speed": 0.35,
        "glitch": 0.45,
        "brow_angle": 25.0,
        "pulse_hz": 0.9,
        "label": "LOCKDOWN // INPUT SEALED",
    },
}


# Names that are both a website and a native desktop program. On Windows,
# "open spotify" means launch the program; "open spotify website" means the
# web player.
DESKTOP_AND_WEB = {"spotify", "discord", "chatgpt"}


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
        # Time/date must answer locally: it needs no model, and routing it to the
        # cloud made "what time is it" fail with the "no AI connection" notice.
        if re.search(
            r"(\b(what\s+time\s+is\s+it|what's\s+the\s+time|whats\s+the\s+time|what\s+is\s+the\s+time|"
            r"current\s+time|time\s+now|what\s+time\s+now)\b|^what\s+time$|^time$)"
            r"|(\b(what's\s+the\s+date|whats\s+the\s+date|what\s+date\s+is\s+it|today's\s+date|today\s+date)\b|^what\s+date$)"
            r"|(\bjam\s+berapa|\bpukul\s+berapa|\bsekarang\s+jam|\bhari\s+apa\b|\btanggal\s+berapa|\btanggal\s+hari\s+ini)",
            t,
        ):
            return "datetime"
        if re.search(r"\b(task\s*manager|taskmgr)\b", t):
            return "task_manager"
        if re.search(r"\b(volume|suara|mute|unmute|bisukan|kecilkan|besarkan|keraskan)\b", t):
            return "volume"
        if re.search(r"\b(play|pause|jeda|putar|next track|prev track|lagu selanjutnya|lagu sebelumnya|media)\b", t):
            return "media"
        if re.search(r"https?://|\b(buka\s+website|open\s+website|open\s+link|buka\s+link)\b", t):
            return "open_url"
        # Known websites are opened in the browser, not launched as programs.
        # Checked before open_app so "open youtube" does not look like an app.
        # Names that are ALSO desktop programs (Spotify, Discord, ChatGPT's
        # desktop client) only count as sites when the user says "website".
        # Without this, "open spotify" opened the web player in a browser
        # instead of launching Spotify — the opposite of what a PC command
        # means on a machine where the program is installed.
        site_m = re.match(
            r"^(?:please\s+)?(?:buka|open|launch|visit|go\s+to)\s+"
            r"(?:(?:the|a|an|website|situs|link)\s+)?"
            r"(youtube|github|google|gmail|chatgpt|gemini|instagram|tiktok|spotify)\b(.*)$",
            t,
        )
        if site_m and not re.search(r"\b(chrome|browser|edge|app|aplikasi|tab)\b", site_m.group(2)):
            if site_m.group(1) not in DESKTOP_AND_WEB or "website" in t or "situs" in t or "link" in t:
                return "open_url"
        if re.search(
            r"\b(buka|open|jalankan|launch|start|buka\s+aplikasi|buka\s+program|open\s+program)\b\s+"
            # Tolerate an article, possessive or Indonesian lead-in:
            # "open the calculator", "buka aplikasi kalkulator", "open my notepad",
            # "bukain saya vscode". Without this, "open the calculator please"
            # fell through to the AI and failed.
            r"(?:(?:the|a|an|my|its|aplikasi|app|program|programnya|saya|aku)\s+)?"
            # `vscodenya` / `vscodeku` are the same app with a possessive suffix.
            r"(vscode(?:nya|ku)?|vs\s*code|visual\s*studio\s*code|code|notepad|calc|calculator|kalkulator|cmd|command\s*prompt|"
            r"terminal|windows\s*terminal|powershell|explorer|file\s*explorer|"
            r"chrome|google\s*chrome|edge|ms\s*edge|microsoft\s*edge|spotify|discord|paint|ms\s*paint|"
            r"word|ms\s*word|microsoft\s*word|excel|ms\s*excel|microsoft\s*excel|browser|vlc|"
            # Programs that only exist as Start Menu shortcuts on this machine.
            # These are resolved through the Start Menu index, so a name that
            # Windows knows how to open is enough to route here.
            r"steam|photoshop|obs|obs\s*studio|zoom|winrar|brave|firefox|nvidia|geforce|"
            r"filmora|gimp|skype|outlook|onenote|teams|telegram|whatsapp|slack|"
            r"android\s*studio|pycharm|intellij|sublime|postman|notion|figma|"
            r"settings|pengaturan|store|microsoft\s*store|task\s*manager|"
            r"control\s*panel|device\s*manager|snipping\s*tool|camera|kamera)\b",
            t,
        ):
            return "open_app"

        # Generic "open <anything>" from the Start Menu. The specific list above
        # already had its chance; anything else that looks like a program name
        # is routed to the app launcher, which resolves it through PATH, the
        # registry, then the Start Menu, and finally falls back to typing the
        # name into the Windows Start search — exactly what a human would do.
        # Kept conservative (1-3 words, no path separators, no file/document
        # words) so "open the file config.json and read it" stays a task.
        generic = re.match(
            r"^(?:please\s+)?(?:buka|open|jalankan|launch|start)\s+"
            r"(?:(?:the|a|an|my|aplikasi|app|program)\s+)?"
            r"([a-z0-9][a-z0-9 .+\-]{1,28})$",
            t,
        )
        if generic and not re.search(r"[\\/]|\.(json|py|txt|md|js|ts|csv|log|html|css)$", t):
            words = generic.group(1).split()
            # "code" is deliberately NOT in the blocklist: it is the VS Code CLI
            # name, so blocking it made "open visual studio code" fall through to
            # the AI. Words that clearly mean editing work stay blocked.
            if 1 <= len(words) <= 3 and not re.search(
                r"\b(file|files|berkas|folder|doc|document|tab|page|url|link|website|script|error|issue)\b",
                t,
            ):
                return "open_app"
        if t.startswith(("/code", "/revise", "/undo", "/redo", "/open_vscode")) or re.search(r"\b(coding|ngoding|buatkan kode|write code|create file|buat file|revisi kode|undo kode|redo kode)\b", t):
            return "coding"
        if t.startswith("/smarthome") or re.search(r"\b(lampu|light|lights|bluetooth|hdmi|cast|smart\s*home|tv)\b", t):
            return "smarthome"
        if t.startswith("/scan") or re.search(r"\b(scan malware|virus scan|pindai malware|cek keamanan)\b", t):
            return "scan"
        if t.startswith("/research") or re.search(r"\b(deep research|riset mendalam)\b", t):
            return "research"
        if re.search(r"\b(shutdown|shut\s+down|matikan\s+pc|matikan\s+komputer|restart|reboot|mulai\s+ulang|hapus\s+file|delete\s+file|remove\s+file|hapus\s+berkas|format\s+disk|mkfs|diskpart|reg\s+delete)\b", t) or re.search(r"\b(format\s+[a-z]:|rm\s+-[a-z]*[rf])", t):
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
