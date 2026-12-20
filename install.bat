@echo off
REM ===========================================================================
REM  ULTRON v1.0.0 // SILENT INSTALLER
REM  Installs Python deps, the gesture model and .env with ZERO prompts.
REM  Everything is logged to reports\install.log.
REM  Run:  install.bat            (silent, recommended)
REM        install.bat /verbose   (show pip output)
REM ===========================================================================
setlocal EnableExtensions EnableDelayedExpansion
title ULTRON // Silent Installer

set "ROOT=%~dp0"
cd /d "%ROOT%"

if /I "%~1"=="/verbose" (set "PIP_QUIET=") else (set "PIP_QUIET=--quiet")

echo ===========================================================================
echo   ULTRON v1.0.0 // NEON HIGH UNIFIED  -  SILENT INSTALL
echo ===========================================================================
echo.

REM ---- 1. Workspace folders ------------------------------------------------
REM These must exist BEFORE any log redirection: on a fresh extraction there
REM are no empty directories, and ">> reports\install.log" fails silently when
REM reports\ is missing, losing the whole install record.
for %%D in (reports config backups assets\models assets\voices workspace\writing captures\shots captures\videos captures\vision) do (
    if not exist "%%D" mkdir "%%D" >nul 2>&1
)

REM ---- 2. Locate a usable Python ------------------------------------------
set "PYEXE="
for %%P in (py python python3) do (
    if not defined PYEXE (
        where %%P >nul 2>&1 && set "PYEXE=%%P"
    )
)
if not defined PYEXE (
    echo [FAIL] Python 3.10+ was not found on PATH.
    echo        Install it from https://www.python.org/downloads/ and tick
    echo        "Add python.exe to PATH", then run this installer again.
    exit /b 1
)
echo [OK] Using Python launcher: %PYEXE%

REM ---- 3. Create the virtual environment ----------------------------------
if not exist ".venv\Scripts\python.exe" (
    echo [INFO] Creating virtual environment...
    %PYEXE% -m venv .venv >> reports\install.log 2>&1
    if not exist ".venv\Scripts\python.exe" (
        echo [FAIL] Could not create .venv. See reports\install.log
        exit /b 1
    )
)
set "VPY=.venv\Scripts\python.exe"
echo [OK] Virtual environment ready.

REM ---- 4. Silent dependency install ---------------------------------------
echo [INFO] Installing all dependencies silently ^(log: reports\install.log^)...
"%VPY%" -m pip install --upgrade pip %PIP_QUIET% >> reports\install.log 2>&1
"%VPY%" -m pip install -r requirements.txt %PIP_QUIET% >> reports\install.log 2>&1

REM Vision stack is installed package-by-package so one missing wheel does not
REM abort the rest. Failures degrade features; they never block the app.
for %%P in (numpy "opencv-python" "mediapipe" "Pillow") do (
    "%VPY%" -m pip install %%P %PIP_QUIET% >> reports\install.log 2>&1
    if errorlevel 1 (echo [WARN] Optional package %%P skipped - feature degrades) else (echo [OK] %%P)
)
echo [OK] Dependency pass finished.

REM ---- 5. Native offline LLM runtime (optional) ----------------------------
"%VPY%" -m pip install "llama-cpp-python" %PIP_QUIET% >> reports\install.log 2>&1
if errorlevel 1 (
    echo [WARN] llama-cpp-python unavailable - the 0ms offline library is still active
) else (
    echo [OK] Native GGUF runtime ready ^(drop .gguf into assets\models^)
)

REM ---- 6. Gesture model ----------------------------------------------------
if not exist "assets\models\gesture_recognizer.task" (
    echo [INFO] Fetching MediaPipe gesture model...
    "%VPY%" -c "import urllib.request,os;d='assets/models/gesture_recognizer.task';os.makedirs('assets/models',exist_ok=True);urllib.request.urlretrieve('https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task',d);print('[OK] gesture model',os.path.getsize(d)//1000000,'MB')" >> reports\install.log 2>&1
    if exist "assets\models\gesture_recognizer.task" (echo [OK] Gesture model ready) else (echo [WARN] Gesture model not downloaded - gestures degrade)
) else (
    echo [OK] Gesture model already present
)

REM ---- 7. .env -------------------------------------------------------------
if not exist ".env" (
    if exist ".env.example" (
        copy /y ".env.example" ".env" >nul
        echo [OK] Created .env from .env.example
    )
)

REM ---- 8. Machine profile + module self-test ------------------------------
echo [INFO] Profiling this machine and self-testing modules...
"%VPY%" main.py --discover >> reports\install.log 2>&1
"%VPY%" main.py --self-test
if errorlevel 1 (echo [WARN] Some modules reported errors - see above) else (echo [OK] All modules loaded)

echo.
echo ===========================================================================
echo   INSTALL COMPLETE
echo   Launch: run_ultron.bat
echo   Log   : reports\install.log
echo   No API key? ULTRON runs on its offline library until you add one in the UI.
echo ===========================================================================
if /I "%~1"=="/pause" pause
exit /b 0
