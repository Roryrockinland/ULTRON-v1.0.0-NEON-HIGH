"""Structural shape analysis: does the face READ as a face? (silhouette + focal hierarchy)."""
import sys
from PySide6.QtGui import QImage


def lum(c):
    return 0.2126 * c.red() + 0.7152 * c.green() + 0.0722 * c.blue()


img = QImage(sys.argv[1])
w, h = img.width(), img.height()
cx, cy = w // 2, h // 2

# 1. ASCII silhouette map of the central region
print("=== silhouette map (X = bright feature, + = mid, . = dark) ===")
x0, x1 = cx - 330, cx + 330
y0, y1 = cy - 360, cy + 360
cols, rows = 62, 30
for r in range(rows):
    line = []
    for cidx in range(cols):
        x = x0 + int((x1 - x0) * cidx / cols)
        y = y0 + int((y1 - y0) * r / rows)
        # take the brightest pixel in a small cell so thin highlights show up
        best = 0
        for dx in range(0, (x1 - x0) // cols, 2):
            for dy in range(0, (y1 - y0) // rows, 2):
                if 0 <= x + dx < w and 0 <= y + dy < h:
                    best = max(best, lum(img.pixelColor(x + dx, y + dy)))
        line.append("X" if best > 190 else ("+" if best > 95 else ("-" if best > 45 else ".")))
    print("".join(line))


def band(name, y0p, y1p):
    vals = []
    for y in range(cy + y0p, cy + y1p, 2):
        for x in range(cx - 200, cx + 200, 2):
            vals.append(lum(img.pixelColor(x, y)))
    vals.sort()
    p95 = vals[int(len(vals) * 0.95)]
    print(f"{name:12} median={vals[len(vals)//2]:5.1f}  p95={p95:5.1f}  peak={vals[-1]:5.1f}")


print()
print("=== focal hierarchy (eye band MUST out-shine mouth/armour) ===")
band("armour top", -260, -200)
band("brow", -200, -140)
band("EYES", -130, -40)
band("cheeks", -30, 60)
band("MOUTH", 90, 200)
