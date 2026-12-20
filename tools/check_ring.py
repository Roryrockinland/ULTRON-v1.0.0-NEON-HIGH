"""Numeric face checks: head size, red ring presence, and speech flash.

The assistant cannot view images, so visual claims are verified by pixel
statistics only.

    python tools/check_ring.py reports/face_ring_quiet.png reports/face_ring_speaking.png
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QImage  # noqa: E402


def load(path: str) -> QImage:
    img = QImage(path)
    if img.isNull():
        raise SystemExit(f"Cannot read {path}")
    return img.convertToFormat(QImage.Format_RGB32)


def head_bbox(img: QImage) -> tuple[int, int, int, int]:
    """Bounding box of clearly bright helmet pixels.

    The threshold is high on purpose: the reference render has a faint glow and
    vignette around the helmet, so a low cut-off would measure the whole canvas.
    """
    xs, ys = [], []
    for y in range(0, img.height(), 2):
        for x in range(0, img.width(), 2):
            c = img.pixelColor(x, y)
            r, g, b = c.red(), c.green(), c.blue()
            lum = (r * 299 + g * 587 + b * 114) // 1000
            sat = max(r, g, b) - min(r, g, b)
            if lum > 110 and sat < 70:
                xs.append(x)
                ys.append(y)
    if not xs:
        return (0, 0, 0, 0)
    return (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))


def red_pixels(img: QImage) -> int:
    n = 0
    for y in range(0, img.height(), 2):
        for x in range(0, img.width(), 2):
            c = img.pixelColor(x, y)
            if c.red() > 150 and c.green() < 110 and c.blue() < 110:
                n += 1
    return n


def ring_red_annulus(img: QImage) -> int:
    """Red pixels outside the head box but inside the canvas: the ring itself."""
    hx, hy, hw, hh = head_bbox(img)
    n = 0
    for y in range(0, img.height(), 2):
        for x in range(0, img.width(), 2):
            inside = hx <= x <= hx + hw and hy <= y <= hy + hh
            if inside:
                continue
            c = img.pixelColor(x, y)
            if c.red() > 140 and c.green() < 110 and c.blue() < 110:
                n += 1
    return n


def main() -> int:
    quiet = load(sys.argv[1])
    speaking = load(sys.argv[2])

    w, h = quiet.width(), quiet.height()
    hx, hy, hw, hh = head_bbox(quiet)
    print(f"canvas        {w}x{h}")
    print(f"head box      x={hx} y={hy} w={hw} h={hh}")
    print(f"head / canvas {(hw / w):.2%} wide, {(hh / h):.2%} tall")

    print(f"red pixels    quiet={red_pixels(quiet)}  speaking={red_pixels(speaking)}")
    print(f"ring annulus  quiet={ring_red_annulus(quiet)}  speaking={ring_red_annulus(speaking)}")

    diff = 0
    for y in range(0, h, 4):
        for x in range(0, w, 4):
            if quiet.pixel(x, y) != speaking.pixel(x, y):
                diff += 1
    total = (h // 4) * (w // 4)
    print(f"flash delta   {diff}/{total} sampled pixels differ ({diff / total:.1%})")

    ok = hw <= w * 0.80 and ring_red_annulus(quiet) > 300 and diff / total > 0.02
    print("RESULT       ", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
