INSTALL_BAT = r'''@echo off
title ULTRON v1.0.0 — NEON HIGH UNIFIED Installer (Offline Core + NVIDIA NIM API)
color 0D

if not exist "reports" mkdir reports
if not exist "config" mkdir config
if not exist "backups" mkdir backups
if not exist "captures\shots" mkdir captures\shots
if not exist "captures\videos" mkdir captures\videos
if not exist "captures\vision" mkdir captures\vision
if not exist "assets\models" mkdir assets\models
if not exist "assets\voices" mkdir assets\voices
if not exist "workspace\writing" mkdir workspace\writing

echo ============================================================================
echo   ULTRON v1.0.0 // NEON HIGH UNIFIED EDITION — 20 CORE MODULES + V2V
echo   Dual-Brain: Primary OFFLINE Core + NVIDIA NIM Cloud API
echo   Program ^& System Architecture by Rory Prayana (RORYROCKINLAND)
echo   Powered by Gemini Neon High  ^|  MIT License
echo ============================================================================
echo.

if not exist ".venv" (
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Python 3.10+ is required and must be added to PATH.
        pause
        exit /b 1
    )
)

call .venv\Scripts\activate.bat

echo [INFO] Installing Core dependencies (log -> reports\install.log)...
python -m pip install --upgrade pip > reports\install.log 2>&1
pip install -r requirements.txt >> reports\install.log 2>&1

echo [INFO] Ensuring PySide6 Desktop HUD is installed...
python -c "import PySide6" >nul 2>&1
if errorlevel 1 (
    echo [INFO] Installing PySide6...
    pip install PySide6 >> reports\install.log 2>&1
)
python -c "import PySide6" >nul 2>&1
if errorlevel 1 (
    echo [WARN] PySide6 could not be installed automatically. See reports\install.log.
) else (
    echo [OK] PySide6 Desktop HUD ready.
)

echo [INFO] Ensuring Microphone support (SpeechRecognition + PyAudio)...
pip install SpeechRecognition PyAudio >> reports\install.log 2>&1
if errorlevel 1 (
    echo [WARN] PyAudio direct install failed. Trying fallback via pipwin...
    pip install pipwin >> reports\install.log 2>&1
    pipwin install pyaudio >> reports\install.log 2>&1
)

if not exist ".env" (
    copy .env.example .env > nul
    echo [OK] Created .env from .env.example.
)

echo.
echo ============================================================================
echo   CHOOSE YOUR DUAL-BRAIN AI SETUP:
echo   [1] Offline Primary Only (Layer 1 0ms Library + 20 Modules + PC Control)
echo   [2] Offline Primary + Native GGUF Local LLM (llama-cpp-python, Zero Ollama)
echo   [3] Offline Primary + NVIDIA NIM Cloud API (Priority-1 NVIDIA_API_KEY in .env)
echo ============================================================================
set /p AI_CHOICE="Select option [1 / 2 / 3] (default 1): "

if "%AI_CHOICE%"=="2" (
    echo [INFO] Installing Native Python Offline AI runtime (llama-cpp-python + huggingface-hub)...
    pip install llama-cpp-python huggingface-hub >> reports\install.log 2>&1
    echo [OK] Installed! Drop .gguf files into assets\models\ or run /ai_download qwen2.5-coder-1.5b inside ULTRON.
)
if "%AI_CHOICE%"=="3" (
    echo [INFO] Get your NVIDIA NIM API Key at: https://build.nvidia.com
    echo        Paste it into NVIDIA_API_KEY inside .env (optional fallback: ClassAI / Gemini).
)

echo.
echo [LEARNING] Running First-Install PC Discovery ^& 20-Module Self-Test...
python main.py --discover
python main.py --self-test

echo.
echo ============================================================================
echo   ULTRON v1.0.0 NEON HIGH UNIFIED INSTALLATION COMPLETE!
echo   Launch with: run_ultron.bat  (or: .venv\Scripts\python.exe main.py)
echo ============================================================================
pause
'''

INSTALL_SH = r'''#!/usr/bin/env bash
set -e

mkdir -p reports config backups captures/shots captures/videos captures/vision assets/models assets/voices workspace/writing

echo "============================================================================"
echo "  ULTRON v1.0.0 // NEON HIGH UNIFIED EDITION — 20 CORE MODULES + V2V"
echo "  Dual-Brain: Primary OFFLINE Core + NVIDIA NIM Cloud API"
echo "  Program & System Architecture by Rory Prayana (RORYROCKINLAND)"
echo "  Powered by Gemini Neon High  |  MIT License"
echo "============================================================================"
echo ""

if [ ! -d ".venv" ]; then
    python3 -m venv .venv
fi

source .venv/bin/activate
python -m pip install --upgrade pip > reports/install.log 2>&1
pip install -r requirements.txt >> reports/install.log 2>&1 || echo "[WARN] Optional package notice; see reports/install.log"

echo "[INFO] Ensuring PySide6 Desktop HUD is installed..."
if ! python -c "import PySide6" >/dev/null 2>&1; then
    pip install PySide6 >> reports/install.log 2>&1 || echo "[WARN] PySide6 install failed; see reports/install.log"
fi

pip install SpeechRecognition PyAudio >> reports/install.log 2>&1 || echo "[WARN] PyAudio may need system PortAudio (e.g. sudo apt install portaudio19-dev)."

if [ ! -f ".env" ]; then
    cp .env.example .env
    echo "[OK] Created .env from .env.example."
fi

echo ""
echo "Choose your Dual-Brain AI Setup:"
echo "  [1] Offline Primary Only (Layer 1 0ms Library + 20 Modules + PC Controls)"
echo "  [2] Offline Primary + Native GGUF Local LLM (llama-cpp-python, zero Ollama)"
echo "  [3] Offline Primary + NVIDIA NIM Cloud API (set NVIDIA_API_KEY in .env)"
read -r -p "Select option [1/2/3] (default 1): " AI_CHOICE || AI_CHOICE="1"

if [ "$AI_CHOICE" = "2" ]; then
    echo "[INFO] Installing llama-cpp-python & huggingface-hub..."
    pip install llama-cpp-python huggingface-hub >> reports/install.log 2>&1 || echo "[WARN] Check reports/install.log"
    echo "[OK] Native Offline AI runtime ready! Drop .gguf files into assets/models/ or run /ai_download."
elif [ "$AI_CHOICE" = "3" ]; then
    echo "[TIP] Generate NVIDIA_API_KEY at https://build.nvidia.com and paste into .env"
fi

echo "[LEARNING] Running First-Install PC Discovery & 20-Module Self-Test..."
python main.py --discover
python main.py --self-test

echo ""
echo "============================================================================"
echo "  ULTRON v1.0.0 NEON HIGH UNIFIED INSTALLATION COMPLETE!"
echo "  Launch with: source .venv/bin/activate && python main.py"
echo "============================================================================"
'''