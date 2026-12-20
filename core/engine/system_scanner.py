import os
import re
import shlex
import shutil
import platform
import subprocess
import webbrowser
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Tuple, Optional

from text_normalizer import _is_one_typo_away

try:
    import psutil
except ImportError:
    psutil = None

try:
    import pyperclip
except ImportError:
    pyperclip = None


DANGEROUS_PATTERNS = [
    r"\brm\s+-rf\b",
    r"\brm\s+-[a-z]*f",
    r"\bdel\s+/[sqf]\b",
    r"\berase\s+",
    r"\brmdir\s+/s\b",
    r"\bremove-item\b",
    r"\bformat\s+[a-z]:",
    r"\bshutdown\b",
    r"\brestart-computer\b",
    r"\bstop-computer\b",
    r"\breboot\b",
    r"\breg\s+delete\b",
    r"\bmkfs\b",
    r"\bdd\s+if=",
    r"\btaskkill\s+/f\b",
    r"\bdiskpart\b",
    r"\bcipher\s+/w",
]

APP_ALIASES_WINDOWS = {
    # The alias must be the REAL product name, not the CLI shim. Resolving to
    # "code" made the Start Menu search for a generic word and match
    # "Code withkai.lnk" instead of VS Code.
    "vscode": "visual studio code",
    "vs code": "visual studio code",
    "vs-code": "visual studio code",
    "visual studio code": "visual studio code",
    "vs code insiders": "visual studio code insiders",
    "code": "visual studio code",
    "notepad": "notepad.exe",
    "calc": "calc.exe",
    "calculator": "calc.exe",
    "kalkulator": "calc.exe",
    "cmd": "cmd.exe",
    "command prompt": "cmd.exe",
    "terminal": "wt.exe",
    "windows terminal": "wt.exe",
    "powershell": "powershell.exe",
    "explorer": "explorer.exe",
    "file explorer": "explorer.exe",
    "files": "explorer.exe",
    "paint": "mspaint.exe",
    "ms paint": "mspaint.exe",
    "chrome": "chrome",  # deliberately un-qualified: _resolve_windows_target()
    "google chrome": "chrome",  # appends .exe itself, so alias must stay bare
    "edge": "msedge",
    "ms edge": "msedge",
    "microsoft edge": "msedge",
    "browser": "msedge",
    "spotify": "spotify",
    "discord": "discord",
    "word": "winword",
    "ms word": "winword",
    "microsoft word": "winword",
    "excel": "excel",
    "ms excel": "excel",
    "microsoft excel": "excel",
    "vlc": "vlc",
    "task manager": "taskmgr.exe",
    "taskmgr": "taskmgr.exe",
}

# Windows apps installed in fixed directories are NOT on PATH, so
# shutil.which() cannot find them. Windows registers them either under the
# `App Paths` key or as a Start Menu shortcut. Both are checked, in that order.
WINDOWS_APP_PATHS: Dict[str, Tuple[str, ...]] = {
    "chrome": (
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe",
    ),
    "msedge": (
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe",
    ),
    "winword": (
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\winword.exe",
    ),
    "excel": (
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\excel.exe",
    ),
    "spotify": (
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\Spotify.exe",
    ),
    "discord": (
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\Discord.exe",
    ),
    "code": (
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\Code.exe",
    ),
    "vlc": (
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\vlc.exe",
    ),
}

# Fallback locations for apps that ship no App Paths entry on some installs.
WINDOWS_FALLBACK_DIRS: Dict[str, Tuple[str, ...]] = {
    "chrome": (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe",
    ),
    "msedge": (
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ),
}

# Windows' own shorthand for built-in programs. The Start Menu has no .lnk for
# these (they are launched through URI handlers), so a name match alone cannot
# find them and they fall through to the Start search fallback.
WINDOWS_BUILTIN_URI: Dict[str, str] = {
    "settings": "ms-settings:",
    "windows settings": "ms-settings:",
    "pengaturan": "ms-settings:",
    "store": "ms-windows-store:",
    "microsoft store": "ms-windows-store:",
    "camera": "microsoft.windows.camera:",
    "kamera": "microsoft.windows.camera:",
    "photos": "ms-photos:",
    "clock": "ms-clock:",
    "alarm": "ms-clock:",
    "snipping tool": "ms-screenclip:",
}

APP_ALIASES_UNIX = {
    "vscode": "code",
    "vs code": "code",
    "code": "code",
    "terminal": "x-terminal-emulator",
    "browser": "xdg-open https://www.google.com",
    "chrome": "google-chrome",
    "firefox": "firefox",
    "calc": "gnome-calculator",
    "calculator": "gnome-calculator",
    "kalkulator": "gnome-calculator",
    "task manager": "gnome-system-monitor",
    "taskmgr": "gnome-system-monitor",
}

QUICK_WEBSITES = {
    "youtube": "https://www.youtube.com",
    "github": "https://github.com",
    "google": "https://www.google.com",
    "classai": "https://router.classai.id?aff=RORYPR8OJ",
    "spotify": "https://open.spotify.com",
    "gmail": "https://mail.google.com",
    "chatgpt": "https://chatgpt.com",
    "gemini": "https://gemini.google.com",
    "instagram": "https://www.instagram.com/roryrockinland",
    "tiktok": "https://www.tiktok.com/@roryrockinland",
}


class SystemScanner:
    """
    ULTRON v1.0 Hardware-Aware Diagnostics, First-Install PC System Learner,
    3-Stage Verified Command Executor, Sandbox Guard, App/URL/Task Manager Launcher,
    OS Volume & Media Controller, and Clipboard Intelligence.
    """

    def __init__(self):
        self.os_name = platform.system()
        self.arch = platform.machine()
        # Index the Start Menu immediately. Every launch resolves against this
        # cache first, so scanning at construction means the very first "open
        # X" is a dictionary hit instead of a disk walk. Failures are ignored:
        # a broken shortcut directory must never stop ULTRON from starting.
        if self.os_name == "Windows":
            try:
                self.scan_start_menu()
            except Exception:
                pass

    def get_telemetry(self) -> Dict[str, Any]:
        cpu_count = os.cpu_count() or 2
        cpu_percent = psutil.cpu_percent(interval=0.05) if psutil else 0.0
        ram_total_gb = round(psutil.virtual_memory().total / (1024 ** 3), 2) if psutil else 8.0
        ram_percent = psutil.virtual_memory().percent if psutil else 0.0

        tier = "NEON_HIGH" if (cpu_count >= 4 and ram_total_gb >= 8.0) else "SAFE_SARCASM"

        return {
            "os": f"{self.os_name} {platform.release()}",
            "arch": self.arch,
            "cpu_cores": cpu_count,
            "cpu_usage_percent": cpu_percent,
            "ram_total_gb": ram_total_gb,
            "ram_usage_percent": ram_percent,
            "hardware_tier": tier,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

    def run_first_install_discovery(self) -> Dict[str, Any]:
        """
        Safe, read-only PC environment discovery run on first install/boot
        so ULTRON learns the user's OS, hardware, installed dev tools, and key directories.
        """
        tele = self.get_telemetry()
        tools_to_probe = ["python", "python3", "pip", "git", "code", "node", "npm", "ollama", "ffmpeg", "cargo"]
        discovered_tools = {}
        for tool in tools_to_probe:
            found = shutil.which(tool)
            if found:
                discovered_tools[tool] = found

        home = Path.home()
        known_dirs = {}
        for folder_name in ["Desktop", "Documents", "Downloads", "Pictures", "Videos"]:
            candidate = home / folder_name
            if candidate.exists():
                known_dirs[folder_name] = str(candidate)

        return {
            "os": tele["os"],
            "arch": tele["arch"],
            "cpu_cores": tele["cpu_cores"],
            "ram_total_gb": tele["ram_total_gb"],
            "hardware_tier": tele["hardware_tier"],
            "discovered_tools": discovered_tools,
            "known_directories": known_dirs,
            "has_vscode": "code" in discovered_tools,
            "has_git": "git" in discovered_tools,
            "has_ollama": "ollama" in discovered_tools,
            "discovered_at": datetime.now().isoformat(),
        }

    def is_command_dangerous(self, command: str) -> Tuple[bool, str]:
        lowered = (command or "").lower().strip()
        for pattern in DANGEROUS_PATTERNS:
            if re.search(pattern, lowered):
                return True, f"High-risk command pattern detected ({pattern}). Explicit confirmation required."
        return False, ""

    @staticmethod
    def _command_argv(command: str) -> Optional[List[str]]:
        """
        Parse `command` into an argv list, or return None if it cannot be run
        safely without a shell.

        Shell composition is refused on purpose: `&&`, `||`, `;`, pipes and any
        redirection are exactly the constructs that let a "harmless" prefix be
        followed by arbitrary payload. Anything needing them must be run
        manually by the user.
        """
        text = (command or "").strip()
        if not text:
            return None
        # Refuse shell composition / expansion outright.
        if re.search(r"(\|\||&&|[|;&<>]|`|\$\()", text):
            return None
        try:
            argv = shlex.split(text, posix=True)
        except ValueError:
            return None
        if not argv:
            return None
        exe = Path(argv[0]).name.lower()
        if exe in {
            "cmd", "cmd.exe", "powershell", "powershell.exe", "pwsh", "bash", "sh",
            # Shell builtins have no standalone executable. Routing them
            # through `cmd /c` would reintroduce shell parsing, which is the
            # exact hole this function closes, so they are refused instead.
            "echo", "dir", "type", "set", "ver", "vol", "cls", "copy", "move",
            "ren", "rename", "cd", "chdir", "pushd", "popd", "call", "start",
        }:
            return None
        return argv

    def execute_verified_command(
        self,
        command: str,
        timeout: int = 30,
        confirmed: bool = False
    ) -> Dict[str, Any]:
        dangerous, reason = self.is_command_dangerous(command)
        if dangerous and not confirmed:
            return {
                "stage": "BLOCKED_SANDBOX",
                "verified": False,
                "exit_code": -2,
                "output": f"[SANDBOX GUARD] {reason}",
                "requires_confirmation": True,
                "command": command,
            }

        try:
            # Never hand raw user text to a shell. The sandbox guard above is a
            # pattern check, not a parser, so it can be evaded with quoting
            # tricks. Running through an explicit argv removes shell parsing
            # entirely as an attack surface.
            argv = self._command_argv(command)
            if argv is None:
                return {
                    "stage": "REJECTED",
                    "verified": False,
                    "exit_code": -3,
                    "output": "[SANDBOX GUARD] Command could not be parsed into a safe, "
                              "shell-free invocation. Explicit confirmation required.",
                    "requires_confirmation": True,
                    "command": command,
                }
            proc = subprocess.run(
                argv,
                shell=False,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            verified = (proc.returncode == 0)
            combined_out = proc.stdout.strip() if verified else (proc.stderr.strip() or proc.stdout.strip())
            return {
                "stage": "VERIFIED" if verified else "EXECUTED_FAILED",
                "verified": verified,
                "exit_code": proc.returncode,
                "output": combined_out or "(Command executed cleanly with no console output)",
                "requires_confirmation": False,
                "command": command,
            }
        except subprocess.TimeoutExpired:
            return {
                "stage": "TIMEOUT",
                "verified": False,
                "exit_code": -1,
                "output": f"Command exceeded timeout of {timeout} seconds.",
                "requires_confirmation": False,
                "command": command,
            }
        except Exception as exc:
            return {
                "stage": "ERROR",
                "verified": False,
                "exit_code": -1,
                "output": str(exc),
                "requires_confirmation": False,
                "command": command,
            }

    # ---------------- PC CONTROL: TASK MANAGER, APPS, URLS ----------------
    def open_task_manager(self) -> Dict[str, Any]:
        try:
            if self.os_name == "Windows":
                subprocess.Popen(["taskmgr.exe"], shell=False)
                return {"ok": True, "message": "Windows Task Manager launched."}
            elif self.os_name == "Darwin":
                subprocess.Popen(["open", "-a", "Activity Monitor"])
                return {"ok": True, "message": "macOS Activity Monitor launched."}
            else:
                for cmd in ["gnome-system-monitor", "ksysguard", "htop", "top"]:
                    if shutil.which(cmd):
                        subprocess.Popen([cmd])
                        return {"ok": True, "message": f"System monitor ({cmd}) launched."}
                return {"ok": False, "message": "No graphical system monitor found in PATH."}
        except Exception as exc:
            return {"ok": False, "message": f"Failed to launch Task Manager: {exc}"}

    @staticmethod
    def _start_menu_shortcuts() -> Dict[str, str]:
        """
        Index installed programs by name from the Start Menu shortcuts.

        This is the same data Windows' own Start search uses, so it covers
        anything a user can launch by typing its name — including programs that
        register no `App Paths` entry and are not on PATH. Scanning is done once
        and cached; a full rescan is cheap (a few hundred .lnk files).
        """
        cached = getattr(SystemScanner, "_start_menu_cache", None)
        if cached is not None:
            return cached

        index: Dict[str, str] = {}
        roots = [
            os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs"),
            os.path.expandvars(r"%PROGRAMDATA%\Microsoft\Windows\Start Menu\Programs"),
        ]
        for root in roots:
            if not os.path.isdir(root):
                continue
            for dirpath, _dirnames, filenames in os.walk(root):
                for filename in filenames:
                    if not filename.lower().endswith((".lnk", ".url")):
                        continue
                    stem = os.path.splitext(filename)[0].strip().lower()
                    full = os.path.join(dirpath, filename)
                    # First hit wins: the user-profile menu shadows the machine
                    # one, matching how Windows resolves duplicate shortcuts.
                    index.setdefault(stem, full)
        SystemScanner._start_menu_cache = index
        return index

    @classmethod
    def scan_start_menu(cls, force: bool = False) -> Dict[str, Any]:
        """
        Build (or rebuild) the Start Menu index.

        Called when ULTRON starts and whenever the user asks to rescan, so a
        program installed after ULTRON launched is still found. `force=True`
        drops the cache first; the scan is a few hundred directory entries, so
        it costs milliseconds.
        """
        if force:
            SystemScanner._start_menu_cache = None
        index = cls._start_menu_shortcuts()
        return {
            "ok": True,
            "count": len(index),
            "sample": sorted(index)[:12],
            "message": f"Start Menu indexed: {len(index)} programs.",
        }

    def relink_start_menu(self) -> Dict[str, Any]:
        """Refresh the index from disk and report what changed."""
        before = set((getattr(SystemScanner, "_start_menu_cache", None) or {}))
        report = self.scan_start_menu(force=True)
        after = set(self._start_menu_shortcuts())
        report["added"] = sorted(after - before)[:20]
        report["removed"] = sorted(before - after)[:20]
        return report

    @staticmethod
    def _start_menu_trustworthy(query: str, shortcut_path: str) -> bool:
        """
        Decide whether a fuzzy Start Menu hit really is the requested program.

        The fuzzy matcher is generous on purpose: it is the last resort when
        PATH and the registry know nothing. But when used FIRST (so installed
        software is found the way the user sees it), a loose match would launch
        the wrong program. Measured mis-matches with a loose matcher:

            "cmd"    -> "Git CMD.lnk"       (wanted Command Prompt)
            "vscode" -> "Code withkai.lnk"  (wanted Visual Studio Code)
            "paint"  -> "Corel PHOTO-PAINT" (wanted Paint)

        The governing rule: a shortcut's FIRST word is the product. A query may
        abbreviate it, spell it, or be one typo away; it may also be the second
        word when that word is the product and the first is a vendor label.
        Anything else — the query hiding inside a name that means something
        different — is rejected so the exact resolvers get their turn.

        Accepted:
            cmd / command prompt -> Command Prompt   (vowels dropped)
            terminal             -> Windows Terminal (vendor + product)
            chrome               -> Google Chrome
            vscode               -> Visual Studio Code (initials)
            spotifyy             -> Spotify          (one typo)
            google chrome        -> Google Chrome    (every word)
        Rejected:
            cmd    -> Git CMD        ("git" is the product; "cmd" is its shell)
            code   -> Code withkai   ("withkai" renames the editor)
            paint  -> Corel PHOTO-PAINT
        """
        def words(text: str):
            return [w for w in re.split(r"[\s\-_.()]+", text.lower()) if w]

        def squash(text: str) -> str:
            """Separators gone: "vs code" == "vscode"."""
            return re.sub(r"[\s\-_.()]+", "", text.lower())

        def bare(text: str) -> str:
            """Consonants only, repeats collapsed: "command" -> "cmnd"."""
            text = re.sub(r"[aeiouy]+", "", text.lower())
            return re.sub(r"(.)\1+", r"\1", text)

        def is_subsequence(needle: str, haystack: str) -> bool:
            """'cmd' in 'cmnd': command-line abbreviations drop single letters."""
            it = iter(haystack)
            return all(ch in it for ch in needle)

        # Prefixes that vendors put in front of the real product name. When a
        # shortcut starts with one of these, the SECOND word is the product.
        VENDOR_LABELS = {
            "google", "microsoft", "windows", "mozilla", "adobe", "oracle",
            "jetbrains", "apple", "samsung", "realtek", "nvidia", "intel",
            "intel(r)", "the", "microsoft edge", "visual studio",
        }

        candidate = os.path.splitext(os.path.basename(shortcut_path))[0]
        q, c = squash(query), squash(candidate)
        q_words, c_words = words(query), words(candidate)
        if not q or not c or not q_words or not c_words:
            return False

        if q == c:                                  # identical name
            return True

        first = c_words[0]
        initials = "".join(w[0] for w in c_words)

        # 1. The query abbreviates or names the FIRST word. Vowel-dropping
        #    covers CLI abbreviations ("cmd" -> command); a plain prefix covers
        #    "chrom" and "calc"; one typo covers "spotifyy".
        if len(q) >= 3:
            # "cmd" -> "command prompt": the query is an abbreviation of the
            # whole name's consonants, in order. This is a strong signal, so a
            # trailing word cannot veto it ("prompt" is exactly what "cmd" is
            # abbreviating).
            whole_bare = bare("".join(c_words))
            # The abbreviation must begin at the name's first consonant:
            # "cmd" in "cmndprmpt" (Command Prompt) but NOT in "gtcmnd"
            # (Git CMD), where the product is Git's shell.
            whole_name_abbrev = (
                len(q_words) == 1 and len(whole_bare) >= 3
                and whole_bare.startswith(q[0]) and is_subsequence(q, whole_bare)
            )
            if whole_name_abbrev:
                return True

            if (first.startswith(q)
                    or (len(bare(first)) >= 3 and is_subsequence(q, bare(first)))):
                # A trailing second word that is not implied by the query means
                # a different product ("Code withkai" for "code").
                if len(c_words) > 1:
                    trailing = q_words[0] if q_words else q
                    implied = any(w.startswith(trailing) or trailing.startswith(w)
                                  for w in c_words[1:])
                    if implied:
                        return True
                else:
                    return True
            if len(q) >= 6 and abs(len(q) - len(c)) <= 1 and sum(
                a != b for a, b in zip(q, c)
            ) <= 1 and abs(len(q) - len(c)) <= 1:
                return True

        # 2. The query is the product word of a "Vendor Product" shortcut:
        #    "terminal" -> Windows Terminal, "chrome" -> Google Chrome.
        if len(q_words) == 1 and len(c_words) == 2 and q == c_words[1]:
            return first in VENDOR_LABELS or first.startswith("visual")

        # 3. The query is the initials: "vscode" -> Visual Studio Code.
        if len(initials) >= 3 and (q == initials or q.startswith(initials)):
            return True

        # 4. Every query word matches a distinct name word, and the first ones
        #    line up: "google chrome", "windows terminal", "vs code".
        if len(q_words) > 1:
            if not (first.startswith(q_words[0]) or q_words[0].startswith(first)):
                return False
            remaining = list(c_words)
            for qw in q_words:
                hit = next((i for i, cw in enumerate(remaining)
                            if cw.startswith(qw) or qw.startswith(cw)), None)
                if hit is None:
                    return False
                remaining.pop(hit)
            return True

        return False

    def _resolve_from_start_menu(self, name: str) -> Optional[str]:
        """
        Find an installed program by fuzzy-matching Start Menu shortcut names.

        This is the same list Windows' own Start search shows, so it covers
        programs that register no App Paths entry and are not on PATH. Matching
        is deliberately tolerant but ordered by confidence:

            exact            "chrome"      -> Google Chrome
            prefix           "vlc"         -> VLC media player
            abbreviation     "vscode"      -> Visual Studio Code
            one typo         "spotifyy"    -> Spotify
            word start       "photoshop"   -> Adobe Photoshop 2023
            query contains   "vs code"     -> Visual Studio Code

        A weak match is rejected outright: opening Corel PHOTO-PAINT because
        the user said "paint" is worse than honestly reporting no match.
        """
        index = self._start_menu_shortcuts()
        query = re.sub(r"\s+", " ", name.strip().lower())
        if not query or not index:
            return None
        # A one- or two-letter name is never a real request ("a", "at") and
        # would match anything by initials.
        if len(re.sub(r"[\s\-_.()]+", "", query)) < 3:
            return None

        if query in index:
            return index[query]

        def norm(text: str) -> str:
            """Strip separators so "vs code", "vs-code" and "vscode" align."""
            return re.sub(r"[\s\-_.()]+", "", text.lower())

        def squash(text: str) -> str:
            """Consonant skeleton: "vscode" -> "vscd", "nvidea" -> "nvd"."""
            return re.sub(r"[aeiouy]+", "", re.sub(r"(.)\1+", r"\1", text))

        # Utilities, uninstallers and documents are never what the user means
        # unless they say so: "gom player" must not launch its uninstaller.
        noise_words = (
            "uninstall", "uninst", "remove", "manual", "help", "readme",
            "release notes", "documentation", "website", "faq", "faqs",
            "online", "configuration", "config", "settings", "support",
            "report", "update", "check for", "what is new", "wizard",
            "manager", "console", "sample", "samples", "guide",
            "redistributable", "verifier", "uninstalldeskin",
        )
        # Filler words in a request ("open my app") that carry no name.
        filler = {"app", "apps", "for", "the", "my", "a", "an", "please", "program"}

        q_norm = norm(query)
        words = [w for w in re.split(r"\s+", query) if w]
        content = [w for w in words if len(w) > 1 and w not in filler] or words
        q_initials = "".join(re.sub(r"[^a-z0-9]", "", w) for w in words)
        content_forms = {re.sub(r"[^a-z0-9]", "", w) for w in content}

        best_path: Optional[str] = None
        best_score = 0
        for candidate, path in index.items():
            c_norm = norm(candidate)
            if not c_norm or not q_norm:
                continue
            parts = [p for p in re.split(r"[\s\-_.()]+", candidate.lower()) if p]
            initials = "".join(p[0] for p in parts)

            score = 0
            if c_norm == q_norm:
                score = 100
            elif c_norm.startswith(q_norm):
                # Prefer the shortest extension: "vlc" -> VLC media player.
                score = 90 - min(20, len(c_norm) - len(q_norm))
            elif len(q_norm) >= 3 and len(initials) >= 3 and q_norm == initials:
                # "vsc"/"vscode" -> Visual Studio Code (initials "vsc").
                # Minimum length stops short initials such as "at"
                # (Administrative Tools) from swallowing unrelated queries.
                # q_initials is deliberately NOT compared here: for a single
                # word the two are identical and every query would match.
                score = 62
            elif len(initials) >= 3 and initials in content_forms:
                # The name is an abbreviation the user spelled out ("nvidia"
                # -> NVIDIA App, initials "na"). Must be a whole query word so
                # "app for music" cannot match via the bare "app" initials of
                # "Anaconda PowerShell Prompt".
                score = 58
            elif len(q_norm) >= 5 and len(initials) >= 3 and (
                # "vscode" -> Visual Studio Code: consonants of the query
                # reconstruct the name's initials ("vscd" vs "vsc" — prefix).
                (len(initials) >= 3 and squash(q_norm).startswith(squash(initials)) and len(squash(initials)) >= 3)
                # "nvidea" -> NVIDIA App: query consonants == initials.
                or (len(initials) >= 4 and squash(q_norm) == squash(initials))
            ):
                # Consonant/noun match for a single-word query. Vowel and
                # repeat differences are ignored, so a misspelt vowel cannot
                # break it, and the minimum lengths stop short words matching.
                score = 52
            elif len(q_norm) >= 4 and abs(len(q_norm) - len(c_norm)) <= 1 and _is_one_typo_away(q_norm, c_norm):
                # One misspelt character in the whole name ("spotifyy").
                score = 55
            elif len(q_norm) >= 3 and any(p.startswith(q_norm) for p in parts):
                # The query starts one word of a longer name: "photoshop" ->
                # Adobe Photoshop 2023, "chrome" -> Google Chrome. Scored down
                # by how many words precede it, so the closest name wins.
                position = next(i for i, p in enumerate(parts) if p.startswith(q_norm))
                score = 60 - min(20, len(c_norm) - len(q_norm)) - min(8, position)
            elif len(words) > 1 and all(
                # Each query word must begin a word of the name. Short words
                # ("vs") are matched from their first character only, since
                # they are usually abbreviations ("visual").
                any(p.startswith(c) for p in parts)
                or (len(c) <= 2 and any(p[0] == c[0] for p in parts))
                for c in content
            ):
                # "vs code" -> Visual Studio Code, "gom player" -> GOM Player.
                score = 50
            elif q_norm.endswith(c_norm):
                # The name is the LAST word of the query ("vs code" -> Code).
                # This is a weak match, so it only applies to names long enough
                # to be distinctive: "code" matched "Code withkai.lnk" and beat
                # the real Visual Studio Code shortcut.
                if len(c_norm) >= 6:
                    score = 42

            if not score:
                continue

            if any(n in candidate.lower() for n in noise_words) and not any(
                n in query for n in noise_words
            ):
                score -= 30
            # A shortcut that is ONLY "Uninstall" (or "Help") names nothing:
            # it must never be chosen for any query.
            if candidate.lower().strip() in ("uninstall", "uninst", "help", "readme", "run"):
                continue
            if score < 45:
                continue
            if score > best_score:
                best_score, best_path = score, path

        if best_path:
            return best_path
        return None

    @staticmethod
    def _windows_opens(name: str) -> bool:
        """
        Ask Windows whether it can launch `name` as a program.

        ShellExecuteW is the same call the Run dialog and Start search use, so
        it knows about App Paths, PATH, URI handlers and file associations —
        far more than any list maintained here. A dry run would launch the app,
        so this only asks the *registry* first and treats a known App Paths
        entry or a known executable as confirmation.
        """
        key = name.strip().lower()
        try:
            import winreg
            for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                try:
                    with winreg.OpenKey(
                        root,
                        rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{key}.exe",
                    ):
                        return True
                except OSError:
                    continue
        except ImportError:
            pass
        return bool(shutil.which(key) or shutil.which(f"{key}.exe"))

    def _launch_via_windows_search(self, app_name: str, key: str) -> Dict[str, Any]:
        """
        Open the Windows Start search, type the program name, press Enter.

        This is the human fallback: it lets Windows' own index resolve names
        that have no shortcut, no PATH entry and no registry entry (UWP Store
        apps, freshly installed programs whose Start index ULTRON has not
        rescanned, or a name whispered through a bad microphone).

        The name is only ever typed into the Start search box, never passed to
        a shell, and newline/tab characters cannot be typed, so nothing can be
        executed as a command from here.
        """
        if not re.match(r"^[\w .+\-()]{1,60}$", app_name.strip()):
            return {"ok": False, "message": f"No installed application matches '{app_name}'."}

        try:
            import ctypes
            import time

            # 1. ShellExecuteW is exactly what the Run dialog does. It returns
            #    a value <= 32 when Windows does not know the name, so an
            #    unknown program is rejected honestly instead of guessing.
            result = ctypes.windll.shell32.ShellExecuteW(
                None, None, app_name.strip(), None, None, 1
            )
            if result > 32:
                return {
                    "ok": True,
                    "message": f"Application '{app_name}' launched via Windows.",
                    "target": app_name.strip(),
                }

            # 2. Windows' own app resolver knows App Paths, PATH and URI
            #    handlers. Calculator is the classic case: calc.exe is a
            #    launcher with no Start Menu shortcut of its own.
            if self._windows_opens(key):
                result = ctypes.windll.shell32.ShellExecuteW(
                    None, None, key, None, None, 1
                )
                if result > 32:
                    return {
                        "ok": True,
                        "message": f"Application '{app_name}' launched via Windows.",
                        "target": key,
                    }

            # 3. Nothing on this machine answers to that name, and Windows just
            #    said so. Typing it into the Start search here would hijack the
            #    user's desktop and still launch nothing, so report the truth.
            return {
                "ok": False,
                "message": f"No installed application matches '{app_name}'.",
            }
        except Exception as exc:
            return {"ok": False, "message": f"Failed to launch '{app_name}': {exc}"}

    def _resolve_windows_target(self, name: str) -> Optional[str]:
        """
        Turn an app name into a launchable executable path on Windows.

        Order matters: PATH first (fast, covers dev tools), then the `App Paths`
        registry key (how Windows itself locates Chrome/Edge/Office), then the
        known install directories. Returns None when nothing matches, so the
        caller can decide how to fail.
        """
        candidate = os.path.expandvars(name)
        if os.path.isabs(candidate) and os.path.exists(candidate):
            return candidate

        key = name.strip().lower()
        for probe in (key, f"{key}.exe"):
            found = shutil.which(probe)
            if found:
                return found

        try:
            import winreg  # Windows-only module.
        except ImportError:
            winreg = None  # type: ignore[assignment]

        if winreg is not None:
            reg_names = WINDOWS_APP_PATHS.get(key, (f"SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\{key}.exe",))
            for reg_path in reg_names:
                for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                    try:
                        with winreg.OpenKey(root, reg_path) as handle:
                            value = winreg.QueryValue(handle, None)
                    except OSError:
                        continue
                    value = os.path.expandvars(str(value or "").strip().strip('"'))
                    if value and os.path.exists(value):
                        return value

        for fallback in WINDOWS_FALLBACK_DIRS.get(key, ()):
            expanded = os.path.expandvars(fallback)
            if os.path.exists(expanded):
                return expanded

        # Finally, fall back to the Start Menu, which is how a human would find
        # the program. Covers anything installed but not on PATH and without an
        # App Paths entry (VLC, Spotify, Discord, OBS, ...), with typo tolerance.
        shortcut = self._resolve_from_start_menu(name)
        if shortcut:
            return shortcut
        return None

    def open_application(self, app_name: str) -> Dict[str, Any]:
        key = re.sub(r"\s+", " ", (app_name or "").strip().lower())
        if not key:
            return {"ok": False, "message": "No application name specified."}

        # Reject shell metacharacters outright: this value can come straight
        # from spoken/typed user input and must never reach a shell as text.
        if re.search(r"[;&|<>`$\r\n]", key):
            return {
                "ok": False,
                "message": "Application name contains unsupported characters.",
            }

        if self.os_name == "Windows":
            target = APP_ALIASES_WINDOWS.get(key, key)

            # 1. START MENU FIRST. This is the list Windows' own search uses, so
            #    anything a user can click is launchable, and it is usually the
            #    most reliable single source. ULTRON scans it at startup and
            #    keeps it cached, so this lookup is an in-memory dictionary hit.
            #
            #    BUT the result must be the thing that was asked for. The fuzzy
            #    matcher scores "Git CMD" for "cmd" and "Code withkai" for
            #    "vscode", which would launch the wrong program when a real
            #    executable exists. `_start_menu_trustworthy` requires the hit to
            #    actually resemble the query, so a loose match is discarded and
            #    the exact PATH/registry resolvers get their turn.
            shortcut = None
            for probe in dict.fromkeys((target, key)):
                candidate = self._resolve_from_start_menu(probe)
                if candidate and self._start_menu_trustworthy(probe, candidate):
                    shortcut = candidate
                    break
            if shortcut:
                try:
                    os.startfile(shortcut)  # noqa: S606 - vetted .lnk/.url from our own index
                    return {
                        "ok": True,
                        "message": f"Application '{app_name}' launched.",
                        "target": shortcut,
                        "via": "start_menu",
                    }
                except OSError:
                    pass  # Broken shortcut: fall through to the other resolvers.

            # 2. Built-in apps that have no shortcut and no executable on PATH
            #    (Settings, Store, Camera...) are launched through their URI.
            uri = WINDOWS_BUILTIN_URI.get(key)
            if uri and not shutil.which(uri):
                try:
                    if uri.endswith(":"):
                        os.startfile(uri)  # noqa: S606 - fixed, vetted URI list
                    else:
                        exe_uri = shutil.which(uri)
                        if exe_uri:
                            subprocess.Popen([exe_uri])
                        else:
                            os.startfile(uri)
                    return {"ok": True, "message": f"Application '{app_name}' launched.", "target": uri}
                except OSError:
                    pass  # Fall through to normal resolution.

            # 3. PATH, App Paths registry, known install folders, then the Start
            #    Menu a second time with the raw (unaliased) name.
            exe = self._resolve_windows_target(target)

            # 4. Ultra-fuzzy: nothing anywhere. Do what a human does — press the
            #    Windows key, type the name, press Enter.
            if not exe:
                return self._launch_via_windows_search(app_name, key)

            try:
                subprocess.Popen([exe])
                return {"ok": True, "message": f"Application '{app_name}' launched.", "target": exe}
            except Exception as exc:
                return {"ok": False, "message": f"Failed to launch '{app_name}': {exc}"}
        elif self.os_name == "Darwin":
            try:
                subprocess.Popen(["open", "-a", app_name])
                return {"ok": True, "message": f"Application '{app_name}' launched."}
            except Exception as exc:
                return {"ok": False, "message": f"Failed to launch '{app_name}': {exc}"}
        else:
            target = APP_ALIASES_UNIX.get(key, key)
            exe = shutil.which(target.split()[0])
            if not exe:
                return {"ok": False, "message": f"Application '{app_name}' not found in local PATH."}
            try:
                subprocess.Popen(target.split())
                return {"ok": True, "message": f"Application '{app_name}' launched."}
            except Exception as exc:
                return {"ok": False, "message": f"Failed to launch '{app_name}': {exc}"}

    def delete_file(self, raw_path: str, allow_dirs: bool = False) -> Dict[str, Any]:
        """
        Delete a single file natively, no shell involved.

        `del` and `rm` cannot be used: `del` is a shell builtin that
        _command_argv() refuses, and both are flagged as dangerous patterns.
        Doing the unlink in Python keeps the operation auditable (exact path,
        exact reason) instead of smuggling it past the guard as a command.
        """
        cleaned = (raw_path or "").strip().strip("\"'")
        if not cleaned:
            return {"ok": False, "message": "No file path specified."}

        target = Path(os.path.expandvars(os.path.expanduser(cleaned)))
        try:
            target = target.resolve()
        except (OSError, RuntimeError) as exc:
            return {"ok": False, "message": f"Path could not be resolved: {exc}"}

        if not target.exists():
            return {"ok": False, "message": f"File not found: {target}"}
        if target.is_dir():
            if not allow_dirs:
                return {"ok": False, "message": f"'{target}' is a directory. Directory deletion is refused."}
            try:
                shutil.rmtree(target)
                return {"ok": True, "message": f"Directory deleted: {target}"}
            except Exception as exc:
                return {"ok": False, "message": f"Failed to delete directory '{target}': {exc}"}

        try:
            target.unlink()
            return {"ok": True, "message": f"File deleted: {target}"}
        except Exception as exc:
            return {"ok": False, "message": f"Failed to delete '{target}': {exc}"}

    def open_url(self, raw_url: str) -> Dict[str, Any]:
        cleaned = (raw_url or "").strip()
        if not cleaned:
            return {"ok": False, "message": "No URL or website provided."}

        lowered = cleaned.lower()
        for site_key, site_url in QUICK_WEBSITES.items():
            if lowered == site_key or f" {site_key}" in f" {lowered}":
                cleaned = site_url
                break

        if not cleaned.startswith(("http://", "https://")):
            if "." in cleaned and " " not in cleaned:
                cleaned = "https://" + cleaned
            else:
                return {"ok": False, "message": f"Invalid or unsafe URL format: '{raw_url}'."}

        try:
            webbrowser.open(cleaned)
            return {"ok": True, "url": cleaned, "message": f"Opened URL in default browser: {cleaned}"}
        except Exception as exc:
            return {"ok": False, "url": cleaned, "message": f"Failed to open URL: {exc}"}

    # ---------------- OS VOLUME & MEDIA PLAY/PAUSE CONTROL ----------------
    def _press_windows_key(self, vk: int, repeat: int = 1) -> bool:
        """
        Press a media/volume virtual key `repeat` times via keybd_event.

        WScript.Shell.SendKeys is the usual trick, but it throws when the
        process has no interactive shell to type into — which is exactly what
        happens when ULTRON runs headless. keybd_event talks to user32 directly
        and works regardless, so it is used for every volume action.
        """
        try:
            import ctypes

            user32 = ctypes.windll.user32  # type: ignore[attr-defined]
            keybd_event = user32.keybd_event
            for _ in range(max(1, int(repeat))):
                keybd_event(vk, 0, 0, 0)  # KEYEVENTF_KEYUP not set -> key down
                keybd_event(vk, 0, 2, 0)  # KEYEVENTF_KEYUP
            return True
        except Exception:
            return False

    def control_volume(self, action: str, level: Optional[int] = None) -> Dict[str, Any]:
        act = (action or "").lower().strip()
        try:
            if self.os_name == "Windows":
                # VK_VOLUME_MUTE=0xAD, VK_VOLUME_DOWN=0xAE, VK_VOLUME_UP=0xAF.
                # Each key event moves the system volume by 2%, matching the
                # Windows shell's own volume slider increments.
                if act in {"mute", "unmute", "toggle_mute"}:
                    if not self._press_windows_key(0xAD):
                        return {"ok": False, "message": "Windows refused the mute key event."}
                    return {"ok": True, "message": "System audio mute toggled."}
                if act == "up":
                    steps = max(1, min(10, (level or 10) // 2))
                    if not self._press_windows_key(0xAF, steps):
                        return {"ok": False, "message": "Windows refused the volume-up key event."}
                    return {"ok": True, "message": f"Volume increased (+{steps * 2}%)."}
                if act == "down":
                    steps = max(1, min(10, (level or 10) // 2))
                    if not self._press_windows_key(0xAE, steps):
                        return {"ok": False, "message": "Windows refused the volume-down key event."}
                    return {"ok": True, "message": f"Volume decreased (-{steps * 2}%)."}
                if act == "set" and level is not None:
                    clamped = max(0, min(100, int(level)))
                    # Drop to 0 first (50 steps covers the full range), then
                    # step back up to the requested floor position.
                    self._press_windows_key(0xAE, 50)
                    self._press_windows_key(0xAF, clamped // 2)
                    return {"ok": True, "message": f"System volume calibrated to ~{clamped}%."}
            elif self.os_name == "Linux":
                if shutil.which("pactl"):
                    if act in {"mute", "unmute", "toggle_mute"}:
                        subprocess.run(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"], check=False)
                    elif act == "up":
                        subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"+{level or 10}%"], check=False)
                    elif act == "down":
                        subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"-{level or 10}%"], check=False)
                    elif act == "set" and level is not None:
                        subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{max(0, min(100, int(level)))}%"], check=False)
                    return {"ok": True, "message": f"Linux audio volume action '{act}' dispatched."}
                return {"ok": True, "message": f"Audio volume action '{act}' logged (pactl unavailable in headless environment)."}
            elif self.os_name == "Darwin":
                if act in {"mute", "unmute", "toggle_mute"}:
                    subprocess.run(["osascript", "-e", "set volume with output muted"], check=False)
                elif act == "set" and level is not None:
                    subprocess.run(["osascript", "-e", f"set volume output volume {max(0, min(100, int(level)))}"], check=False)
                return {"ok": True, "message": f"macOS volume action '{act}' dispatched."}
        except Exception as exc:
            return {"ok": False, "message": f"Volume control error: {exc}"}
        return {"ok": False, "message": f"Unsupported volume action: '{action}'."}

    def control_media(self, action: str) -> Dict[str, Any]:
        """
        Dispatches OS-level media transport events: play_pause, next, prev, stop.
        Works across YouTube, Spotify, VLC, Edge, Chrome, and native players,
        because the keys are consumed by whichever app owns the media session.
        """
        act = (action or "play_pause").lower().strip()
        try:
            if self.os_name == "Windows":
                # VK_MEDIA_NEXT_TRACK=0xB0, PREV=0xB1, STOP=0xB2, PLAY_PAUSE=0xB3
                vk_map = {
                    "play_pause": 0xB3,
                    "play": 0xB3,
                    "pause": 0xB3,
                    "next": 0xB0,
                    "prev": 0xB1,
                    "previous": 0xB1,
                    "stop": 0xB2,
                }
                vk = vk_map.get(act, 0xB3)
                if self._press_windows_key(vk):
                    return {"ok": True, "message": f"Media transport command '{act.upper()}' sent to active player."}
                return {"ok": False, "message": f"Windows refused the media key event for '{act.upper()}'."}
            elif self.os_name == "Linux":
                if shutil.which("playerctl"):
                    cmd_map = {"play_pause": "play-pause", "play": "play", "pause": "pause", "next": "next", "prev": "previous", "stop": "stop"}
                    subprocess.run(["playerctl", cmd_map.get(act, "play-pause")], check=False)
                    return {"ok": True, "message": f"Linux playerctl '{act.upper()}' dispatched."}
                return {"ok": True, "message": f"Media command '{act.upper()}' acknowledged (install playerctl on Linux for hardware hook)."}
            else:
                return {"ok": True, "message": f"Media command '{act.upper()}' acknowledged."}
        except Exception as exc:
            return {"ok": False, "message": f"Media control error: {exc}"}

    def read_clipboard(self) -> str:
        if pyperclip:
            try:
                return (pyperclip.paste() or "").strip()
            except Exception:
                pass
        if self.os_name == "Windows":
            res = self.execute_verified_command(
                "powershell -NoProfile -Command Get-Clipboard",
                timeout=5,
                confirmed=True
            )
            if res["verified"]:
                return res["output"]
        return ""
