#!/usr/bin/env python3
"""
ULTRON v1.0.0 — NEON HIGH UNIFIED Pure Python Autonomous Desktop AI Core
Creator of Engine Architecture & Developer: Rory Prayana (RORYROCKINLAND)
License: MIT
ClassAI Referral Registration: https://router.classai.id?aff=RORYPR8OJ
"""

import argparse
import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
CORE_DIR = ROOT_DIR / "core" / "engine"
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


def run_self_test(router: RouterEngine) -> int:
    print(f"\n--- ULTRON v1.0.0 NEON HIGH UNIFIED SELF-TEST "
          f"({len(router.core_statuses)} CORE MODULES + V2V + KNOWLEDGE) ---")
    failed = [s for s in router.core_statuses if not s.loaded]
    for st in router.core_statuses:
        flag = "OK" if st.loaded else "ERROR"
        print(f"  [{flag:5}] {st.name:18} -> {st.reason}")

    if failed:
        print(f"\nSELF-TEST FAILED: {len(failed)} module(s) failed to load.")
        return 1

    sample_commands = [
        "/status",
        "/modules",
        "/memory view",
        "/teach kopi | Kopi hitam tanpa gula di pagi hari",
        "/like Python dan arsitektur modular",
        "/dislike jawaban terlalu bertele-tele",
        "/profile",
        "/win active",
        "/alarm list",
        "/ambient status",
        "/proofread ini contoh calenfar biss jalan",
        "/form map Nama Lengkap, Email, Password",
        "/solve 2x + 6 = 14",
        "/rec status",
        "/backup list",
        "/ai hardware",
        "/dev status",
        "/login status",
        "/gesture status",
        "/clap status",
        "/ocr status",
        "/game status",
        "/voice status",
        "/voice talk siapa pembuatmu",
        "/vision status",
        "/doctor check",
        "/update status",
        "/files tree .",
        "/screen look",
        "/mouse pos",
    ]
    for cmd in sample_commands:
        res = router.handle_message("self_test", cmd, auto_exec=False)
        if not res or not res.get("reply") or "CORE MODULE ERROR" in res["reply"]:
            print(f"  [FAIL] Error on command: {cmd} -> {res}")
            return 1

    tick = router.poll_background_tick()
    if tick.get("tick", 0) < 1:
        print("  [FAIL] Background poller tick failed.")
        return 1

    print(
        f"\nSELF-TEST PASSED: {len(router.core_statuses)} core modules OK, "
        f"{len(router.plugins.plugins)} external plugins OK, "
        f"{len(sample_commands)} command & Voice-to-Voice checks passed."
    )
    return 0


def run_cli_mode(router: RouterEngine) -> None:
    print("ULTRON v1.0.0 — NEON HIGH UNIFIED (CLI Mode). Type 'exit' to quit.")
    while True:
        try:
            user_input = input("YOU > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not user_input or user_input.lower() in {"exit", "quit"}:
            break
        res = router.handle_message("cli_user", user_input, auto_exec=False)
        print(f"ULTRON > {res.get('reply', '')}")


def main() -> int:
    parser = argparse.ArgumentParser(description="ULTRON v1.0.0 NEON HIGH UNIFIED")
    parser.add_argument("--cli", action="store_true", help="Run in headless CLI mode")
    parser.add_argument("--discover", action="store_true", help="Run first-install PC discovery")
    parser.add_argument("--self-test", action="store_true", help="Run the full module + command self-test")
    parser.add_argument("--install-deps", action="store_true",
                        help="Silently install/repair every dependency, then exit")
    parser.add_argument("--neon-mode", default=os.getenv("ULTRON_NEON_MODE", "NEON_HIGH"))
    args = parser.parse_args()

    # Silent self-healing on boot: install anything that is missing, without
    # asking. This is deliberate for a first run on a clean machine, where the
    # app would otherwise die on `import cv2`. Existing installs are a no-op
    # (every pip call is resolved instantly) and the log lands in
    # reports/install.log. Set ULTRON_AUTO_INSTALL=0 to opt out.
    skip_bootstrap = any((args.discover, args.self_test, args.cli))
    if args.install_deps or (not skip_bootstrap and os.getenv("ULTRON_AUTO_INSTALL", "1") not in {"0", "false", "no"}):
        try:
            from bootstrap import bootstrap
            report = bootstrap(ROOT_DIR, quiet=not args.install_deps)
            if args.install_deps:
                print(f"Bootstrap complete. Failed: {report.get('failed') or 'none'}. "
                      f"Degraded: {report.get('degraded') or 'none'}.")
                return 0
        except Exception as exc:
            print(f"[BOOTSTRAP] Skipped ({exc}). Continuing with what is installed.", file=sys.stderr)

    router = RouterEngine(
        db_path=str(ROOT_DIR / "config" / "ultron_memory.db"),
        agents_dir=str(ROOT_DIR / "agents"),
        plugins_dir=str(ROOT_DIR / "plugins"),
        workspace_dir=str(ROOT_DIR / "workspace"),
        models_dir=str(ROOT_DIR / "assets" / "models"),
        neon_mode=args.neon_mode,
        root_dir=str(ROOT_DIR),
    )

    try:
        if args.discover:
            prof = router.run_first_install_learning()
            print("[ULTRON v1.0.0] First-Install System Learning Complete:")
            print(f"  OS        : {prof['os']} ({prof['arch']})")
            print(f"  Hardware  : {prof['cpu_cores']} cores | {prof['ram_total_gb']} GB RAM | Tier: {prof['hardware_tier']}")
            print(f"  Toolchain : {', '.join(prof['discovered_tools'].keys()) or 'standard python'}")
            return 0

        if args.self_test:
            return run_self_test(router)

        if args.cli:
            run_cli_mode(router)
            return 0

        face_img = ROOT_DIR / "assets" / "ultron-face-reference.png"
        try:
            from desktop_ui.app_window import launch_desktop_app
            return launch_desktop_app(router, face_image_path=str(face_img) if face_img.exists() else None)
        except ImportError as exc:
            print(f"[NOTICE] PySide6 desktop GUI not installed ({exc}). Falling back cleanly to CLI mode...")
            print("         Run install.bat (Windows) or ./install.sh (Linux/macOS) to install PySide6 + Voice engines.\n")
            run_cli_mode(router)
            return 0
    finally:
        router.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
