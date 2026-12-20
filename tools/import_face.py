"""
Import a reference face image into assets/ where the UI looks for it.

The desktop app loads `assets/ultron-face-reference.png` (see main.py). Phone
screenshots and downloads are usually `.webp`, which Qt can read but the app's
path does not look for, so this converts and downscales to a sensible size.

    python tools/import_face.py "C:\\path\\to\\face.webp"
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

TARGET = ROOT / "assets" / "ultron-face-reference.png"
MAX_SIDE = 1400


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2

    src = Path(sys.argv[1]).expanduser()
    if not src.exists():
        print(f"File not found: {src}")
        return 1

    img = QImage(str(src))
    if img.isNull():
        print(f"Could not decode image: {src}")
        return 1
    print(f"source   : {src.name}  {img.width()}x{img.height()}")

    if max(img.width(), img.height()) > MAX_SIDE:
        img = img.scaled(
            MAX_SIDE, MAX_SIDE, Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        print(f"resized  : {img.width()}x{img.height()}")

    if img.hasAlphaChannel():
        img = img.convertToFormat(QImage.Format_ARGB32)

    TARGET.parent.mkdir(parents=True, exist_ok=True)
    if not img.save(str(TARGET), "PNG"):
        print("Failed to write PNG")
        return 1

    print(f"written  : {TARGET}  ({TARGET.stat().st_size} bytes)")
    print("\nRestart ULTRON to use this face.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
