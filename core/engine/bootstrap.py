"""
Silent, idempotent dependency bootstrap for ULTRON.

Runs on first launch (and from install.bat / install.sh) and makes the app
work end-to-end without a single prompt:

    1. Verify a usable Python at runtime.
    2. Create/refresh the virtual environment.
    3. Install every required package, tolerating per-package failure so one
       unavailable wheel never blocks the rest.
    4. Fetch the MediaPipe gesture model if it is missing.
    5. Create .env from .env.example.
    6. Report exactly what is ready, what degraded, and what is offline-only.

Design rules
------------
* Nothing here asks a question. Every step is idempotent: running twice is
  cheap and safe.
* A missing optional package is a DEGRADATION, not an error. The offline
  library must keep working with zero API keys, and the UI must still open
  when OpenCV is unavailable.
* All output goes to reports/install.log; the console gets a short summary.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Tuple

# Packages ULTRON genuinely needs. Ordered roughly by importance so a partial
# failure degrades from "can't draw UI" outward rather than inwards.
CORE_REQUIREMENTS: List[str] = [
    "requests>=2.31.0",
    "psutil>=5.9.8",
    "python-dotenv>=1.0.1",
    "pyperclip>=1.8.2",
    "PySide6>=6.7.0",
]

VOICE_REQUIREMENTS: List[str] = [
    "pyttsx3>=2.90",
    "SpeechRecognition>=3.10.4",
    "sounddevice>=0.4.6",
    "pywin32>=306; sys_platform == 'win32'",
    "pycaw>=20230407; sys_platform == 'win32'",
]

VISION_REQUIREMENTS: List[str] = [
    "numpy>=1.26",
    "opencv-python>=4.9.0",
    "mediapipe>=0.10.14",
    "Pillow>=10.3.0",
]

GESTURE_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/gesture_recognizer/"
    "gesture_recognizer/float16/1/gesture_recognizer.task"
)


def _log(stream, msg: str) -> None:
    print(msg, file=stream, flush=True)


def venv_python(root: Path) -> Path:
    if os.name == "nt":
        return root / ".venv" / "Scripts" / "python.exe"
    return root / ".venv" / "bin" / "python"


def ensure_venv(root: Path, out) -> Tuple[bool, str]:
    """Create .venv if absent. Returns (ok, message)."""
    py = venv_python(root)
    if py.exists():
        return True, f"venv present: {py}"
    base = sys.executable or "python"
    try:
        subprocess.run([base, "-m", "venv", str(root / ".venv")], check=True,
                       stdout=out, stderr=subprocess.STDOUT, timeout=300)
    except Exception as exc:
        return False, f"venv creation failed: {exc}"
    return py.exists(), f"venv created: {py}"


def pip_install(py: Path, packages: List[str], out) -> Dict[str, str]:
    """
    Install `packages` one at a time.

    Per-package installs mean a single unavailable wheel (e.g. a package with
    no build for the current interpreter) cannot stop the others. Results map
    package -> "ok" or the failure reason.
    """
    results: Dict[str, str] = {}
    if not packages:
        return results
    # One combined upgrade keeps the resolver fast; failure is not fatal.
    subprocess.run([str(py), "-m", "pip", "install", "--upgrade", "pip", "--quiet"],
                   stdout=out, stderr=subprocess.STDOUT, timeout=600)
    for pkg in packages:
        try:
            proc = subprocess.run(
                [str(py), "-m", "pip", "install", pkg],
                stdout=out, stderr=subprocess.STDOUT, timeout=900,
            )
            results[pkg] = "ok" if proc.returncode == 0 else f"exit {proc.returncode}"
        except Exception as exc:
            results[pkg] = f"{type(exc).__name__}: {exc}"
    return results


def fetch_gesture_model(root: Path, out) -> str:
    """Download the MediaPipe gesture bundle if it is missing."""
    dest = root / "assets" / "models" / "gesture_recognizer.task"
    if dest.exists() and dest.stat().st_size > 1_000_000:
        return f"gesture model present ({dest.stat().st_size // 1_000_000} MB)"
    try:
        import urllib.request
        dest.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(GESTURE_MODEL_URL, str(dest))
        size = dest.stat().st_size
        return f"gesture model downloaded ({size // 1_000_000} MB)"
    except Exception as exc:
        return f"gesture model unavailable offline ({type(exc).__name__}); gestures degrade"


def ensure_env_file(root: Path) -> str:
    env = root / ".env"
    example = root / ".env.example"
    if env.exists():
        return ".env present"
    if example.exists():
        env.write_text(example.read_text(encoding="utf-8"), encoding="utf-8")
        return ".env created from .env.example"
    return ".env missing and no .env.example to copy"


def ensure_dirs(root: Path) -> None:
    for rel in (
        "reports", "config", "backups", "assets/models", "assets/voices",
        "workspace/writing", "captures/shots", "captures/videos", "captures/vision",
    ):
        (root / rel).mkdir(parents=True, exist_ok=True)


def bootstrap(root: Path, install_vision: bool = True, install_voice: bool = True,
              quiet: bool = False) -> Dict[str, object]:
    """
    Run the whole silent bootstrap and return a machine-readable report.

    `quiet=True` suppresses console noise (used when called from main.py on a
    machine that is already set up).
    """
    root = Path(root).resolve()
    ensure_dirs(root)
    log_path = root / "reports" / "install.log"
    report: Dict[str, object] = {"steps": [], "failed": [], "degraded": []}

    with open(log_path, "a", encoding="utf-8") as log:
        def out_step(msg: str) -> None:
            log.write(msg + "\n")
            log.flush()
            if not quiet:
                _log((sys.stderr if msg.startswith("[FAIL]") else sys.stdout), msg)

        out_step("=" * 70)
        out_step("ULTRON silent bootstrap")

        ok, msg = ensure_venv(root, log)
        report["steps"].append(msg)
        out_step(f"[{'OK' if ok else 'WARN'}] {msg}")

        py = venv_python(root)
        runner = py if py.exists() else Path(sys.executable)

        groups: List[Tuple[str, List[str]]] = [("core", CORE_REQUIREMENTS)]
        if install_voice:
            groups.append(("voice", VOICE_REQUIREMENTS))
        if install_vision:
            groups.append(("vision", VISION_REQUIREMENTS))

        for group_name, pkgs in groups:
            results = pip_install(runner, pkgs, log)
            ok_count = sum(1 for v in results.values() if v == "ok")
            out_step(f"[{group_name}] {ok_count}/{len(results)} packages installed")
            for pkg, status in results.items():
                if status != "ok":
                    report["failed"].append(f"{group_name}:{pkg} ({status})")
                    out_step(f"[WARN] {group_name}:{pkg} -> {status}")

        gesture = fetch_gesture_model(root, log)
        if "unavailable" in gesture:
            report["degraded"].append("gestures")
        out_step(f"[{'OK' if 'unavailable' not in gesture else 'WARN'}] {gesture}")

        env_state = ensure_env_file(root)
        out_step(f"[OK] {env_state}" if "missing" not in env_state else f"[WARN] {env_state}")
        if "missing" in env_state:
            report["degraded"].append("env_file")

        # API-key presence decides whether the cloud layer is usable. Without
        # one, ULTRON must still run fully on the offline library.
        has_key = False
        try:
            for line in (root / ".env").read_text(encoding="utf-8").splitlines():
                if "=" in line and not line.strip().startswith("#"):
                    k, _, v = line.partition("=")
                    if k.strip().endswith("_API_KEY") and v.strip():
                        has_key = True
                        break
        except OSError:
            pass
        report["api_key_present"] = has_key
        out_step(
            "[OK] Cloud AI configured" if has_key
            else "[INFO] No API key yet — running on the offline library until one is added"
        )
        report["steps"].append(f"api_key_present={has_key}")
        out_step("=" * 70)

    return report


if __name__ == "__main__":
    rep = bootstrap(Path(__file__).resolve().parent)
    print(rep.get("steps"))
