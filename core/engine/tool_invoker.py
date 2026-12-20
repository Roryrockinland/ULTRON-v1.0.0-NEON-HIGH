from __future__ import annotations

"""Natural-language access to ULTRON's integrated core modules.

Before this file existed the twenty core modules were reachable only by typing
their slash command (`/ocr scan`, `/solve 2x+3=11`) or by the cloud model
guessing to emit an `<exec_cmd>` shell line. The model was never told the tools
existed, so in ordinary conversation they may as well not have been installed.

`ToolInvoker` closes that gap in two ways:

1. `catalog_prompt()` renders a compact inventory that is injected into the
   system prompt, so the reasoning model knows what it can do.
2. `invoke()` executes `<tool name="ocr" args="scan"/>` tags that come back in
   the model's reply, plus a regex fallback for natural phrasing ("scan the
   screen and read it", "solve 2x + 3 = 11") when the local library answered
   without ever reaching a model.

Every call goes through the module's own `handle()` and is bounded: a tool that
raises, blocks, or returns nothing useful can never take the router down.
"""

import re
from typing import Any, Dict, List, Optional, Tuple

# Machine-readable inventory: module command -> (label, usage example, NL phrases).
# `phrases` are matched against normalised user text; each entry is a trigger
# pattern plus the command prefix it should turn into.
TOOL_SPECS: List[Dict[str, Any]] = [
    {
        "cmd": "ocr",
        "label": "read text from the screen or an image",
        "usage": "ocr scan",
        "phrases": [r"\b(scan|read|extract)\b.*\b(screen|image|picture|photo)\b"],
    },
    {
        "cmd": "solve",
        "label": "solve arithmetic and linear equations with shown steps",
        "usage": "solve 2x + 3 = 11",
        "phrases": [],
    },
    {
        "cmd": "win",
        "label": "list, minimize, maximize or status of desktop windows",
        "usage": "win list | win active | win minimize | win maximize",
        "phrases": [
            r"\b(what|which)\b.*\bwindows?\b.*\bopen\b",
            r"\b(list|show)\b.*\bwindows?\b",
            r"\b(what('s| is) (my |the )?(active|current) window)\b",
            r"\bminimi[sz]e\b.*\b(window|notepad|chrome|browser|vscode)\b",
        ],
    },
    {
        "cmd": "alarm",
        "label": "set timers, alarms and reminders",
        "usage": "alarm set 5m tea | alarm list",
        "phrases": [
            r"\b(remind|reminder|alarm|timer)\b",
            r"\bin \d+\s*(minute|min|hour|hr|second|sec)s?\b",
        ],
    },
    {
        "cmd": "ambient",
        "label": "watch CPU/RAM load and warn on threshold breaches",
        "usage": "ambient status | ambient monitor 85 90",
        "phrases": [r"\b(cpu|ram|memory|system) (load|usage|temperature|status)\b"],
    },
    {
        "cmd": "memory",
        "label": "search or export ULTRON's long-term memory",
        "usage": "memory search wifi | memory export",
        "phrases": [r"\b(memory|remember)\b.*\b(search|show|list|export)\b"],
    },
    {
        "cmd": "profile",
        "label": "show the stored user profile, likes and dislikes",
        "usage": "profile",
        "phrases": [r"\b(what do you know|my profile|what do i like|my preferences)\b"],
    },
    {
        "cmd": "form",
        "label": "map structured form fields and generate autofill templates",
        "usage": "form map name,email,phone",
        "phrases": [r"\b(form|autofill|fill (the )?form)\b"],
    },
    {
        "cmd": "rec",
        "label": "record the screen to a video or take screenshots",
        "usage": "rec start | rec shot | rec stop",
        "phrases": [
            r"\b(record|screen ?record|capture)\b.*\b(screen|desktop|video)\b",
            r"\b(screenshot|screenshots|screen ?shot)\b",
        ],
    },
    {
        "cmd": "backup",
        "label": "back up protected project data into backups/",
        "usage": "backup run | backup list",
        "phrases": [r"\b(back ?up|snapshot)\b.*\b(files?|project|data|memory)\b"],
    },
    {
        "cmd": "write",
        "label": "save or list drafts in workspace/writing/, and proofread text",
        "usage": "write Title | body text   (or)  proofread <text>",
        "phrases": [r"\b(proofread|check (my|this) (grammar|spelling|writing))\b"],
    },
    {
        "cmd": "ai",
        "label": "report AI readiness, hardware tier and configured brains",
        "usage": "ai status | ai hardware",
        "phrases": [],
    },
    {
        "cmd": "dev",
        "label": "check Python syntax, git and editor state",
        "usage": "dev status | dev check workspace",
        "phrases": [r"\b(git status|check (the )?(syntax|code)|dev status)\b"],
    },
    {
        "cmd": "login",
        "label": "store login bookmarks and 2FA reminders without passwords",
        "usage": "login add github | login list",
        "phrases": [r"\b(log ?in|login|password|2fa)\b.*\b(site|website|bookmark|list)\b"],
    },
    {
        "cmd": "gesture",
        "label": "hand-gesture control via webcam",
        "usage": "gesture status | gesture on",
        "phrases": [r"\b(gesture|camera|webcam)\b.*\b(control|on|off|status|enable)\b"],
    },
    {
        "cmd": "clap",
        "label": "double-clap acoustic wake trigger through the microphone",
        "usage": "clap on | clap status",
        "phrases": [r"\b(clap|clapping)\b.*\b(wake|enable|on|status)\b"],
    },
    {
        "cmd": "game",
        "label": "toggle gaming performance mode and telemetry HUD",
        "usage": "game on | game off | game status",
        "phrases": [r"\b(game mode|gaming mode|boost (the )?game)\b"],
    },
    {
        "cmd": "voice",
        "label": "voice-to-voice loop status, TTS and STT control",
        "usage": "voice status | voice on | voice off",
        "phrases": [r"\b(voice (mode|loop)|talk to me|speak to me)\b"],
    },
    {
        "cmd": "vision",
        "label": "watch a region/screen for changes and save snapshots",
        "usage": "vision status | vision watch on",
        "phrases": [r"\b(watch (the )?screen|vision|monitor (the )?screen)\b"],
    },
    {
        "cmd": "doctor",
        "label": "diagnose project folders, permissions and runtime health",
        "usage": "doctor | doctor fix",
        "phrases": [r"\b(diagnos(e|is)|health ?check|doctor|why (is|isn't) .* (broken|working))\b"],
    },
    {
        "cmd": "update",
        "label": "run the silent updater for protected project data",
        "usage": "update check | update run",
        "phrases": [r"\b(update|upgrade)\b.*\b(ultron|system|yourself)\b"],
    },
    {
        "cmd": "files",
        "label": "scan, find, open or run files and folders on disk",
        "usage": "files scan <path> | files find <name> | files run <script>",
        "phrases": [
            r"\b(scan|list|isi)\b.*\b(folder|directory|dir)\b",
            r"\b(find|locate|cari)\b.*\b(file|script|\.py|\.js)\b",
            r"\b(folder|directory)\b.*\b(contents|isinya)\b",
        ],
    },
    {
        "cmd": "screen",
        "label": "read the code shown on screen and repair it",
        "usage": "screen look | screen read | screen capture",
        "phrases": [
            r"\b(read|baca|lihat)\b.*\b(code|kode|screen|layar)\b",
            r"\b(fix|repair|benarkan|betulkan)\b.*\b(code|kode)\b.*\b(screen|layar)\b",
        ],
    },
    {
        "cmd": "mouse",
        "label": "move the pointer, click, scroll and type",
        "usage": "mouse click <x> <y> | mouse move <x> <y> | mouse pos",
        "phrases": [
            r"\b(click|klik)\b.*\b(\d+|button|menu)\b",
            r"\b(move|pindahkan)\b.*\b(mouse|cursor|kursor)\b",
        ],
    },
]

# The model is asked for `<tool name="ocr" args="scan"/>`, but it also writes
# near-misses like `<ultron_tool name="profile" args=""/>`, `<tool:ocr/>` and
# `<tool name="ocr">`. Anything unparsed leaks into the chat as raw markup, so
# the pattern accepts the whole family rather than only the exact spelling.
TOOL_TAG_RE = re.compile(
    r"<\s*(?:ultron[_-]?)?tool[:\s]+"
    r"(?:name\s*=\s*(?:\"|')([\w\-]+)(?:\"|')\s*)?"
    r"(?:args\s*=\s*(?:\"|')([\s\S]*?)(?:\"|'))?\s*/?\s*>",
    re.IGNORECASE,
)
# Catch-all so no tool-shaped fragment is ever shown to the user.
TOOL_TAG_STRIP_RE = re.compile(r"<\s*(?:ultron[_-]?)?tool\b[^>]*?/?>", re.IGNORECASE)

# Phrases that must never be routed into a tool: they are questions *about* a
# capability, or requests for ULTRON to reason rather than act.
_NON_ACTION_MARKERS = (
    "how do i", "how can i", "how to", "what is", "what's", "explain",
    "why does", "why is", "can you teach", "tell me about", "difference between",
)


class ToolInvoker:
    """Executes core-module commands on behalf of the conversation layer."""

    def __init__(self, core_loader, plugins=None) -> None:
        self.core_loader = core_loader
        self.plugins = plugins

    # ------------------------------------------------------------------ info
    def available(self) -> List[str]:
        available = []
        for spec in TOOL_SPECS:
            if self.core_loader.command_map.get(spec["cmd"]) is not None:
                available.append(spec["cmd"])
        return available

    def catalog_prompt(self) -> str:
        """Compact inventory injected into the system prompt."""
        live = set(self.available())
        lines = []
        for spec in TOOL_SPECS:
            if spec["cmd"] in live:
                lines.append(f"- {spec['cmd']}: {spec['label']} (e.g. `{spec['usage']}`)")
        if not lines:
            return ""
        return (
            "[NATIVE TOOLS — you may use these yourself]\n"
            "When the user's request is best served by one of these local tools, "
            "emit a single tag on its own line instead of describing the action:\n"
            '<tool name="TOOL" args="ARGS"/>\n'
            "ULTRON executes it locally and reports the result. Use at most one tool tag per reply. "
            "Never invent tool names outside this list, and never use a tool tag for small talk.\n"
            + "\n".join(lines)
        )

    # -------------------------------------------------------------- matching
    @staticmethod
    def _is_non_action(text: str) -> bool:
        low = text.lower()
        return any(low.startswith(m) or f" {m}" in low for m in _NON_ACTION_MARKERS)

    def match_tool(self, text: str) -> Optional[Tuple[str, str]]:
        """Map a natural-language request onto (command, args) or None."""
        low = (text or "").strip().lower()
        if not low or self._is_non_action(low):
            return None

        live = set(self.available())

        # Arithmetic / linear equations: only when the text really is maths.
        m = re.fullmatch(r"\s*(solve|calculate|compute|hitung)\s+(.+)", low)
        if m and "solve" in live:
            return ("solve", m.group(2).strip())
        if re.fullmatch(r"[\s\dxyz+\-*/=().^]+", low) and re.search(r"[+\-*/=]", low) and "solve" in live:
            return ("solve", low)

        for spec in TOOL_SPECS:
            if spec["cmd"] not in live:
                continue
            for pattern in spec["phrases"]:
                if re.search(pattern, low):
                    return (spec["cmd"], self._args_for(spec["cmd"], low))
        return None

    @staticmethod
    def _args_for(cmd: str, low: str) -> str:
        """Build a sensible argument string from the user's own phrasing."""
        if cmd == "solve":
            # "solve 2x + 3 = 11" / "calculate 15*24" -> the bare expression.
            m = re.match(r"\s*(?:solve|calculate|compute|hitung)\s+(.+)", low)
            return (m.group(1) if m else low).strip()
        if cmd == "alarm":
            # "remind me in 10 minutes to stretch" -> "set 10m stretch"
            dur = re.search(r"(\d+)\s*(minute|min|hour|hr|second|sec)s?", low)
            if dur:
                unit = {"minute": "m", "min": "m", "hour": "h", "hr": "h", "second": "s", "sec": "s"}[dur.group(2)]
                label = re.split(r"\bto\b", low)[-1].strip() if " to " in low else "reminder"
                return f"set {dur.group(1)}{unit} {label[:60]}"
            return "list"
        if cmd == "win":
            if "minimi" in low:
                return "minimize"
            if "maximi" in low:
                return "maximize"
            if re.search(r"\b(active|current)\b", low):
                return "active"
            return "list"
        if cmd == "ocr":
            return "scan"
        if cmd == "rec":
            if "screenshot" in low or "screen shot" in low:
                return "shot"
            if re.search(r"\bstop|end\b", low):
                return "stop"
            return "start"
        if cmd == "write":
            return low.replace("proofread", "").replace("check my grammar", "").strip()
        if cmd == "game":
            if "off" in low or "disable" in low:
                return "off"
            if "status" in low:
                return "status"
            return "on"
        if cmd in {"gesture", "clap", "voice", "vision"}:
            if "off" in low or "disable" in low or "stop" in low:
                return "off"
            if "status" in low:
                return "status"
            return "on"
        if cmd == "memory":
            m = re.search(r"\bsearch\s+(.+)$", low)
            return f"search {m.group(1).strip()}" if m else "list"
        if cmd == "login":
            return "list"
        if cmd == "update":
            return "check"
        if cmd == "ambient":
            return "status"
        return ""

    # -------------------------------------------------------------- execution
    # Module replies are written for logs and HUD panels: they start with a
    # bracketed tag like "[TutorSolver] " and use CLI wording. Spoken back to a
    # human that reads like a debug print, so the tag is stripped and the body
    # is left intact.
    _TAG_RE = re.compile(r"^\s*\[[A-Za-z][\w\s/&]*\]\s*")

    @classmethod
    def humanize(cls, text: str) -> str:
        if not text:
            return text
        return cls._TAG_RE.sub("", text, count=1).strip()

    def run(self, cmd: str, args: str, chat_id: str = "default", lang: str = "en") -> Optional[str]:
        if self.core_loader.command_map.get(cmd) is None:
            return None
        out = self.core_loader.dispatch_command(cmd, args, chat_id=chat_id, lang=lang)
        if out is None:
            return None
        return self.humanize(out)

    def extract_tags(self, reply: str) -> List[Tuple[str, str]]:
        found = []
        for name, args in TOOL_TAG_RE.findall(reply or ""):
            found.append((name.strip().lower(), (args or "").strip()))
        return found

    @staticmethod
    def strip_tags(reply: str) -> str:
        return TOOL_TAG_STRIP_RE.sub("", reply or "").strip()

    def execute_reply_tools(self, reply: str, chat_id: str = "default", lang: str = "en") -> Tuple[str, List[Dict[str, str]]]:
        """Run every tool the model asked for; return (cleaned_reply, results)."""
        calls = self.extract_tags(reply)
        clean = self.strip_tags(reply)
        results: List[Dict[str, str]] = []
        for name, args in calls[:3]:  # bounded: a runaway reply cannot spam tools
            if self.core_loader.command_map.get(name) is None:
                continue
            out = self.run(name, args, chat_id=chat_id, lang=lang)
            if out is None:
                continue
            results.append({"tool": name, "args": args, "output": str(out)[:1200]})
        return clean, results
