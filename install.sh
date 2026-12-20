#!/usr/bin/env bash
# =============================================================================
#  ULTRON v1.0.0 // SILENT INSTALLER (Linux / macOS)
#  Installs every dependency, the gesture model and .env with zero prompts.
#  Run:  chmod +x install.sh && ./install.sh
#        ./install.sh --verbose
# =============================================================================
set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT" || exit 1
mkdir -p reports

if [ "${1:-}" = "--verbose" ]; then PYQ=""; else PYQ=(--quiet); fi

echo "==========================================================================="
echo "  ULTRON v1.0.0 // NEON HIGH UNIFIED  -  SILENT INSTALL"
echo "==========================================================================="

# ---- 1. Locate Python ------------------------------------------------------
PY=""
for cand in python3 python; do
    if command -v "$cand" >/dev/null 2>&1; then PY="$cand"; break; fi
done
if [ -z "$PY" ]; then
    echo "[FAIL] Python 3.10+ not found on PATH."
    exit 1
fi
echo "[OK] Using $PY ($(${PY} --version 2>&1))"

# ---- 2. Virtual environment -----------------------------------------------
if [ ! -x ".venv/bin/python" ]; then
    echo "[INFO] Creating virtual environment..."
    "$PY" -m venv .venv >> reports/install.log 2>&1 || { echo "[FAIL] venv creation failed"; exit 1; }
fi
VPY=".venv/bin/python"
echo "[OK] Virtual environment ready."

# ---- 3. Dependencies -------------------------------------------------------
echo "[INFO] Installing dependencies silently (log: reports/install.log)..."
"$VPY" -m pip install --upgrade pip "${PYQ[@]}" >> reports/install.log 2>&1
"$VPY" -m pip install -r requirements.txt "${PYQ[@]}" >> reports/install.log 2>&1
for pkg in numpy opencv-python mediapipe Pillow; do
    if "$VPY" -m pip install "$pkg" "${PYQ[@]}" >> reports/install.log 2>&1; then
        echo "[OK] $pkg"
    else
        echo "[WARN] $pkg skipped - related feature degrades"
    fi
done

# ---- 4. Native offline LLM runtime ----------------------------------------
if "$VPY" -m pip install llama-cpp-python "${PYQ[@]}" >> reports/install.log 2>&1; then
    echo "[OK] Native GGUF runtime ready"
else
    echo "[WARN] llama-cpp-python unavailable - the offline library is still active"
fi

# ---- 5. Gesture model ------------------------------------------------------
if [ ! -s "assets/models/gesture_recognizer.task" ]; then
    echo "[INFO] Fetching MediaPipe gesture model..."
    "$VPY" - <<'PY' >> reports/install.log 2>&1
import os, urllib.request
os.makedirs("assets/models", exist_ok=True)
urllib.request.urlretrieve(
    "https://storage.googleapis.com/mediapipe-models/gesture_recognizer/"
    "gesture_recognizer/float16/1/gesture_recognizer.task",
    "assets/models/gesture_recognizer.task",
)
print("gesture model downloaded")
PY
    [ -s "assets/models/gesture_recognizer.task" ] && echo "[OK] Gesture model ready" || echo "[WARN] Gesture model not downloaded - gestures degrade"
else
    echo "[OK] Gesture model already present"
fi

# ---- 6. .env ---------------------------------------------------------------
if [ ! -f ".env" ] && [ -f ".env.example" ]; then
    cp .env.example .env
    echo "[OK] Created .env from .env.example"
fi

# ---- 7. Folders ------------------------------------------------------------
mkdir -p reports config backups assets/models assets/voices \
         workspace/writing captures/shots captures/videos captures/vision

# ---- 8. Profile + self-test ------------------------------------------------
echo "[INFO] Profiling this machine and self-testing modules..."
"$VPY" main.py --discover >> reports/install.log 2>&1
"$VPY" main.py --self-test && echo "[OK] All modules loaded" || echo "[WARN] Some modules reported errors"

echo ""
echo "==========================================================================="
echo "  INSTALL COMPLETE"
echo "  Launch: source .venv/bin/activate && python main.py"
echo "  Log   : reports/install.log"
echo "  No API key? ULTRON runs on its offline library until you add one in the UI."
echo "==========================================================================="
