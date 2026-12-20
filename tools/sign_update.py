"""
Sign an update bundle so UpdaterLab will accept it.

The updater refuses any bundle without a valid ULTRON.sig file. Signatures are
HMAC-SHA256 over the bundle's file manifest (relative path + content hash of
every file), using the shared key in ULTRON_UPDATE_KEY.

Usage:
    set ULTRON_UPDATE_KEY=<your-secret>
    python tools/sign_update.py <bundle-dir>

Ship the key only to the machine that produces releases. The applying machine
needs the same key in its environment.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.modules.updater_lab import UpdaterLabModule


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    bundle = Path(sys.argv[1])
    if not bundle.is_dir():
        print(f"Not a directory: {bundle}")
        return 1

    key = os.getenv("ULTRON_UPDATE_KEY", "").strip()
    if not key:
        print("ULTRON_UPDATE_KEY is not set; refusing to sign with an empty key.")
        return 1

    digest = UpdaterLabModule._manifest_digest(bundle)
    sig = UpdaterLabModule.sign_bundle(bundle, key)
    print(f"bundle   : {bundle}")
    print(f"manifest : {digest}")
    print(f"signature: {sig}")
    print(f"written  : {bundle / UpdaterLabModule.SIGNATURE_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
