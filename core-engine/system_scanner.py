import os
import re
import shutil
import platform
import subprocess
import webbrowser
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Tuple, Optional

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
    "vscode": "code",
    "vs code": "code",
    "code": "code",
    "notepad": "notepad.exe",
    "calc": "calc.exe",
    "calculator": "calc.exe",
    "kalkulator": "calc.exe",
    "cmd": "cmd.exe",
    "terminal": "wt.exe",
    "powershell": "powershell.exe",
    "explorer": "explorer.exe",
    "file explorer": "explorer.exe",
    "paint": "mspaint.exe",
    "chrome": "chrome",
    "edge": "msedge",
    "browser": "msedge",
    "spotify": "spotify",
    "discord": "discord",
    "word": "winword",
    "excel": "excel",
    "task manager": "taskmgr.exe",
    "taskmgr": "taskmgr.exe",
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
            proc = subprocess.run(
                command,
                shell=True,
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

    def open_application(self, app_name: str) -> Dict[str, Any]:
        key = (app_name or "").strip().lower()
        if not key:
            return {"ok": False, "message": "No application name specified."}

        if self.os_name == "Windows":
            target = APP_ALIASES_WINDOWS.get(key, key)
            try:
                if target == "code":
                    code_bin = shutil.which("code") or shutil.which("code.cmd")
                    if code_bin:
                        subprocess.Popen([code_bin])
                    else:
                        subprocess.Popen("start code", shell=True)
                elif target in {"chrome", "msedge", "spotify", "discord", "winword", "excel"}:
                    subprocess.Popen(f"start {target}", shell=True)
                else:
                    subprocess.Popen(f"start \"\" \"{target}\"", shell=True)
                return {"ok": True, "message": f"Application '{app_name}' launched.", "target": target}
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
    def control_volume(self, action: str, level: Optional[int] = None) -> Dict[str, Any]:
        act = (action or "").lower().strip()
        try:
            if self.os_name == "Windows":
                # Uses standard Windows WScript.Shell virtual key codes (0 dependencies!)
                if act in {"mute", "unmute", "toggle_mute"}:
                    ps = "(New-Object -ComObject WScript.Shell).SendKeys([char]173)"
                    subprocess.run(["powershell", "-NoProfile", "-Command", ps], timeout=5, check=False)
                    return {"ok": True, "message": "System audio mute toggled."}
                elif act == "up":
                    steps = max(1, min(10, (level or 10) // 2))
                    ps = f"$w=New-Object -ComObject WScript.Shell; 1..{steps} | ForEach-Object {{ $w.SendKeys([char]175) }}"
                    subprocess.run(["powershell", "-NoProfile", "-Command", ps], timeout=5, check=False)
                    return {"ok": True, "message": f"Volume increased (+{steps * 2}%)."}
                elif act == "down":
                    steps = max(1, min(10, (level or 10) // 2))
                    ps = f"$w=New-Object -ComObject WScript.Shell; 1..{steps} | ForEach-Object {{ $w.SendKeys([char]174) }}"
                    subprocess.run(["powershell", "-NoProfile", "-Command", ps], timeout=5, check=False)
                    return {"ok": True, "message": f"Volume decreased (-{steps * 2}%)."}
                elif act == "set" and level is not None:
                    clamped = max(0, min(100, int(level)))
                    steps_up = clamped // 2
                    ps = (
                        "$w=New-Object -ComObject WScript.Shell; "
                        "1..50 | ForEach-Object { $w.SendKeys([char]174) }; "
                        f"1..{steps_up} | ForEach-Object {{ $w.SendKeys([char]175) }}"
                    )
                    subprocess.run(["powershell", "-NoProfile", "-Command", ps], timeout=8, check=False)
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
        Dispatches OS-level media transport keys: play_pause, next, prev, stop.
        Works across YouTube, Spotify, VLC, Edge, Chrome, and native media players.
        """
        act = (action or "play_pause").lower().strip()
        try:
            if self.os_name == "Windows":
                # Virtual Key codes via Windows user32 keybd_event in PowerShell
                vk_map = {
                    "play_pause": "0xB3",
                    "play": "0xB3",
                    "pause": "0xB3",
                    "next": "0xB0",
                    "prev": "0xB1",
                    "previous": "0xB1",
                    "stop": "0xB2",
                }
                vk = vk_map.get(act, "0xB3")
                ps = (
                    "$sig = '[DllImport(\"user32.dll\")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);'; "
                    "$t = Add-Type -MemberDefinition $sig -Name 'MediaKey' -Namespace 'UltronWin' -PassThru; "
                    f"$t::keybd_event({vk}, 0, 0, [UIntPtr]::Zero); "
                    f"$t::keybd_event({vk}, 0, 2, [UIntPtr]::Zero);"
                )
                subprocess.run(["powershell", "-NoProfile", "-Command", ps], timeout=5, check=False)
                return {"ok": True, "message": f"Media transport command '{act.upper()}' sent to active player."}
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
