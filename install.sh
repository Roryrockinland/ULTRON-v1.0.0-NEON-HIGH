#!/usr/bin/env bash
set -e

echo "============================================================================"
echo "  ULTRON v1.0.0 // NEON HIGH EDITION — 3-LAYER AI DESKTOP CORE"
echo "  Program & System Architecture by Rory Prayana (RORYROCKINLAND)"
echo "  Powered by Gemini Hydro & Neon  |  MIT License"
echo "============================================================================"
echo ""
echo "[GREETING] Initializing local ULTRON desktop intelligence environment..."

mkdir -p logs config workspace models

if [ ! -d ".venv" ]; then
    python3 -m venv .venv
fi

source .venv/bin/activate
python -m pip install --upgrade pip > logs/install.log 2>&1
pip install -r requirements.txt >> logs/install.log 2>&1 || echo "[WARN] Optional package notice; see logs/install.log"

if [ ! -f ".env" ]; then
    cp .env.example .env
    echo "[OK] Created .env from .env.example."
fi

echo ""
echo "Choose your AI Engine setup (3-Layer Architecture):"
echo "  [1] Layer 1 Only (0ms Offline Library + PC Controls)"
echo "  [2] Layer 1 + Layer 2 Native Offline AI (llama-cpp-python + GGUF, zero Ollama)"
echo "  [3] Layer 1 + Layer 3 Online Cloud AI (ClassAI: https://router.classai.id?aff=RORYPR8OJ)"
read -r -p "Select option [1/2/3] (default 1): " AI_CHOICE || AI_CHOICE="1"

if [ "$AI_CHOICE" = "2" ]; then
    echo "[INFO] Installing llama-cpp-python & huggingface-hub..."
    pip install llama-cpp-python huggingface-hub >> logs/install.log 2>&1 || echo "[WARN] Check logs/install.log"
    echo "[OK] Native Offline AI runtime ready! Drop .gguf files into models/ or run /ai_download."
elif [ "$AI_CHOICE" = "3" ]; then
    echo "[TIP] Register at https://router.classai.id?aff=RORYPR8OJ and set CLASSAI_API_KEY in .env"
fi

echo "[LEARNING] Running First-Install PC System Discovery..."
python main.py --discover

echo ""
echo "============================================================================"
echo "  ULTRON v1.0.0 NEON HIGH INSTALLATION COMPLETE!"
echo "  Launch with: source .venv/bin/activate && python main.py"
echo "============================================================================"
