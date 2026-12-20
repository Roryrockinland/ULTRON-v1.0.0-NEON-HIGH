#!/usr/bin/env bash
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
