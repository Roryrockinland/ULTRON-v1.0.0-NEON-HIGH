@echo off
title ULTRON v1.0.0 — NEON HIGH Installer (3-Layer AI Setup)
color 0D

echo ============================================================================
echo   ULTRON v1.0.0 // NEON HIGH EDITION — 3-LAYER AI DESKTOP CORE
echo   Program ^& System Architecture by Rory Prayana (RORYROCKINLAND)
echo   Powered by Gemini Hydro ^& Neon  ^|  MIT License
echo ============================================================================
echo.
echo [GREETING] Initializing local ULTRON desktop intelligence environment...

if not exist ".venv" (
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Python 3.10+ is required and must be added to PATH.
        pause
        exit /b 1
    )
)

call .venv\Scripts\activate.bat

echo [INFO] Installing Layer 1 Core, PySide6 HUD, and Voice packages...
python -m pip install --upgrade pip > logs\install.log 2>&1
pip install -r requirements.txt >> logs\install.log 2>&1

if not exist ".env" (
    copy .env.example .env > nul
    echo [OK] Created .env from .env.example.
)

echo.
echo ============================================================================
echo   CHOOSE YOUR AI ENGINE SETUP (3-LAYER ARCHITECTURE):
echo   [1] Layer 1 Only (0ms Offline Library + PC Control — Fastest, 0 MB extra)
echo   [2] Layer 1 + Layer 2 Native Offline AI (llama-cpp-python + GGUF, NO Ollama)
echo   [3] Layer 1 + Layer 3 Online Cloud AI (ClassAI Referral Setup in .env)
echo ============================================================================
set /p AI_CHOICE="Select option [1 / 2 / 3] (default 1): "

if "%AI_CHOICE%"=="2" (
    echo [INFO] Installing Native Python Offline AI runtime (llama-cpp-python + huggingface-hub)...
    pip install llama-cpp-python huggingface-hub >> logs\install.log 2>&1
    echo [OK] Native Offline AI runtime installed! Use /ai_download qwen2.5-coder-1.5b inside ULTRON or drop any .gguf into models\.
)
if "%AI_CHOICE%"=="3" (
    echo [INFO] Register at ClassAI: https://router.classai.id?aff=RORYPR8OJ
    echo        Paste your key into CLASSAI_API_KEY inside .env
    start https://router.classai.id?aff=RORYPR8OJ
)

echo.
echo [LEARNING] Running First-Install PC System Discovery into SQLite Core Memory...
python main.py --discover

echo.
echo ============================================================================
echo   ULTRON v1.0.0 NEON HIGH INSTALLATION COMPLETE!
echo   Launch with: run_ultron.bat  (or: .venv\Scripts\python.exe main.py)
echo ============================================================================
pause
