#!/usr/bin/env python3
"""
ULTRON v1.0.0 — NEON HIGH Pure Python Autonomous Desktop AI Core
Creator of Engine Architecture & Developer: Rory Prayana (RORYROCKINLAND)
License: MIT
ClassAI Referral Registration: https://router.classai.id?aff=RORYPR8OJ
"""

import os
import sys
import argparse
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
CORE_DIR = ROOT_DIR / "core-engine"
if str(CORE_DIR) not in sys.path:
    sys.path.insert(0, str(CORE_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT_DIR / ".env")
except ImportError:
    pass

from router_engine import RouterEngine


def run_cli_mode(router: RouterEngine) -> None:
    brief = router.get_opening_briefing(chat_id="cli_main", lang="en")
    print("=" * 74)
    print("  ULTRON v1.0.0 // NEON HIGH EDITION  (Pure Python CLI Mode)")
    print("  Creator: Rory Prayana (RORYROCKINLAND) | MIT License")
    print("  ClassAI Referral: https://router.classai.id?aff=RORYPR8OJ")
    print("=" * 74)
    print(f"[SYSTEM] {brief['briefing']}")
    print(f"[ULTRON] {brief['voice_greeting']}\n")
    print("Commands: /help, /history, /code <file> <task>, /revise <task>, /undo, /redo, /scan, /focus <goal>, exit\n")

    while True:
        try:
            user_input = input("YOU > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n[ULTRON] Shutting down CLI terminal. Core memory preserved in SQLite.")
            break
        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit", "/exit"}:
            print("[ULTRON] Going offline. Your memory remains locked in SQLite.")
            break
        if user_input.lower() == "/help":
            user_input = "help"

        res = router.handle_message("cli_main", user_input, auto_exec=True)
        tele = res.get("hud_telemetry", {})
        print(f"\n[ULTRON // {tele.get('state', 'ONLINE')}] {res['reply']}\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="ULTRON v1.0.0 — NEON HIGH Desktop AI Core")
    parser.add_argument("--cli", action="store_true", help="Run in terminal CLI mode without desktop GUI")
    parser.add_argument("--discover", action="store_true", help="Run first-install PC system learning discovery and exit")
    parser.add_argument("--neon-mode", default=os.getenv("ULTRON_NEON_MODE", "NEON_HIGH"), help="Visual preset: NEON_HIGH or SAFE")
    args = parser.parse_args()

    router = RouterEngine(
        db_path=str(ROOT_DIR / "config" / "ultron_memory.db"),
        agents_dir=str(ROOT_DIR / "agents"),
        plugins_dir=str(ROOT_DIR / "plugins"),
        workspace_dir=str(ROOT_DIR / "workspace"),
        models_dir=str(ROOT_DIR / "models"),
        neon_mode=args.neon_mode,
    )

    if args.discover:
        prof = router.run_first_install_learning()
        print("[ULTRON v1.0.0] First-Install System Learning Complete:")
        print(f"  OS        : {prof['os']} ({prof['arch']})")
        print(f"  Hardware  : {prof['cpu_cores']} cores | {prof['ram_total_gb']} GB RAM | Tier: {prof['hardware_tier']}")
        print(f"  Toolchain : {', '.join(prof['discovered_tools'].keys()) or 'standard python'}")
        return 0

    if args.cli:
        run_cli_mode(router)
        return 0

    # Launch Pure Python Desktop HUD (PySide6) — zero browser dependency!
    face_img = ROOT_DIR / "assets" / "ultron-face-reference.png"
    try:
        from desktop_ui.app_window import launch_desktop_app
        return launch_desktop_app(router, face_image_path=str(face_img) if face_img.exists() else None)
    except ImportError as exc:
        print(f"[NOTICE] PySide6 desktop GUI not installed ({exc}). Falling back cleanly to CLI mode...")
        print("         Run install.bat (Windows) or ./install.sh (Linux/macOS) to install PySide6 + Voice engines.\n")
        run_cli_mode(router)
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
