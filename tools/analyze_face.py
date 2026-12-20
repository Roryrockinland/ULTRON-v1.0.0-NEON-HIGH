"""Deeper luminance analysis focused on the face region."""
import sys
from PySide6.QtGui import QImage

img = QImage(sys.argv[1])
w, h = img.width(), img.height()
cx, cy = w // 2, h // 2

def region_stats(name, x0, y0, x1, y1):
    n = 0; tot = 0; mx = 0; over200 = 0; sat = 0
    for y in range(max(0, y0), min(h, y1), 2):
        for x in range(max(0, x0), min(w, x1), 2):
            c = img.pixelColor(x, y)
            lum = int(0.2126 * c.red() + 0.7152 * c.green() + 0.0722 * c.blue())
            tot += lum; n += 1
            mx = max(mx, lum)
            if lum > 200: over200 += 1
            s = max(c.red(), c.green(), c.blue()) - min(c.red(), c.green(), c.blue())
            sat += s
    print(f"{name:14} mean_lum={tot/max(1,n):6.1f}  max_lum={mx:3d}  pct>200={over200*100//max(1,n):2d}%  mean_sat={sat/max(1,n):5.1f}")

region_stats("whole", 0, 0, w, h)
region_stats("face box", cx - 300, cy - 320, cx + 300, cy + 320)
region_stats("face core", cx - 150, cy - 160, cx + 150, cy + 160)
region_stats("eyes band", cx - 220, cy - 130, cx + 220, cy - 40)
region_stats("mouth band", cx - 200, cy + 90, cx + 200, cy + 220)
region_stats("ring band", cx - 380, cy - 380, cx + 380, cy + 380)

print()
print("diag: max_lum < 120 => face visibly dim/muddy on most monitors")
print("diag: pct>200==0 across bands => no specular highlights => flat, plastic look")
