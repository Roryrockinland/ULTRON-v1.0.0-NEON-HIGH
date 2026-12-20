"""Capture the CURRENT ULTRON face for before/after comparison."""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage, QPainter

app = QApplication.instance() or QApplication(sys.argv)

mod = sys.argv[1] if len(sys.argv) > 1 else "current"
out_path = sys.argv[2] if len(sys.argv) > 2 else "reports/face_before.png"

if mod == "current":
    from desktop_ui.core_canvas import UltronNeonCanvas as Canvas
else:
    from desktop_ui.ultron_face import UltronNeonCanvas as Canvas

canvas = Canvas(None)
canvas.resize(1100, 900)
mod_state = os.environ.get("FACE_STATE", "ONLINE")
sys.path.insert(0, str(ROOT / "core" / "engine"))
from neon_engine import NeonEngine
neon = NeonEngine()
canvas.apply_neon_modulation(neon.get_visual_modulation(mod_state))
mouth = float(os.environ.get("FACE_MOUTH", "0") or 0)
if mouth > 0:
    canvas.set_mouth_level(mouth, False)
canvas.t = 2.35

# Draw onto a dark backdrop so the transparent canvas is visible in the PNG
from PySide6.QtCore import QPoint, QRect
img = QImage(1100, 900, QImage.Format_ARGB32_Premultiplied)
img.fill(0)
p = QPainter(img)
p.fillRect(QRect(0, 0, 1100, 900), __import__("PySide6.QtGui", fromlist=["QColor"]).QColor(6, 7, 14))
canvas.render(p, QPoint(0, 0))
p.end()

Path(out_path).parent.mkdir(parents=True, exist_ok=True)
img.save(out_path)
print(f"saved {out_path} ({Path(out_path).stat().st_size} bytes)")
