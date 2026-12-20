@echo off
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

echo [INFO] Installing Core, PySide6 HUD, and Voice-to-Voice packages (log -> reports\install.log)...
python -m pip install --upgrade pip > reports\install.log 2>&1
pip install -r requirements.txt >> reports\install.log 2>&1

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
