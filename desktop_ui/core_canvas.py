import math
import random
from pathlib import Path
from typing import Dict, Any, List, Optional

from PySide6.QtCore import Qt, QTimer, QPointF, QRectF
from PySide6.QtGui import (
    QPainter, QColor, QPen, QBrush, QRadialGradient,
    QLinearGradient, QPolygonF, QFont, QPixmap, QPainterPath
)
from PySide6.QtWidgets import QWidget


class UltronNeonCanvas(QWidget):
    """
    ULTRON v1.0.0 — NEON HIGH Pure Python Desktop Holographic Engine (60 FPS).
    Features:
    - 5 Concentric Animated Orbital Rings + 72 Orbiting Neon Particles + Malware Radar Arc (0-100%)
    - Procedural High-Detail Cybernetic ULTRON Face (plus optional local assets/ultron-face-reference.png overlay)
    - Real-time Cursor Parallax Eye Tracking + Expressive Brows (including sneer on condescending scoff!)
    - 11-Bar Animated Mouth Grid Lip-Sync driven by VoiceEngine amplitude
    - Mouse-Hide & 5-Second Screensaver Side-Blur Vignette Framing
    - 9-State Machine: ONLINE, LISTENING, THINKING, SPEAKING, LEARNING, SCANNING, IRRITATED, ANGRY, LOCKDOWN
    """

    def __init__(self, parent=None, face_image_path: Optional[str] = None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMouseTracking(True)

        self.state_name: str = "ONLINE"
        self.primary_rgb = (168, 85, 247)
        self.accent_rgb = (56, 189, 248)
        self.glow_level: float = 0.85
        self.ring_speed: float = 1.0
        self.glitch_level: float = 0.03
        self.brow_angle: float = 6.0
        self.pulse_hz: float = 0.5
        self.state_label: str = "ONLINE // NEON HIGH"

        self.mouth_level: float = 0.0
        self.scoff_active: bool = False
        self.scan_progress: int = 0
        self.face_opacity: float = 1.0
        self.target_face_opacity: float = 1.0
        self.side_blur_alpha: float = 0.0
        self.target_side_blur_alpha: float = 0.0

        self.parallax_x: float = 0.0
        self.parallax_y: float = 0.0
        self.t: float = 0.0

        # Optional reference face image
        self.face_pixmap: Optional[QPixmap] = None
        if face_image_path and Path(face_image_path).exists():
            pm = QPixmap(str(face_image_path))
            if not pm.isNull():
                self.face_pixmap = pm

        # 72 NEON HIGH orbiting particles
        self.particles: List[Dict[str, float]] = []
        for _ in range(72):
            self.particles.append({
                "angle": random.uniform(0.0, math.tau),
                "radius_mul": random.uniform(0.46, 0.96),
                "speed": random.uniform(0.18, 0.72) * random.choice([-1.0, 1.0]),
                "size": random.uniform(1.4, 3.6),
                "alpha": random.uniform(0.35, 0.95),
            })

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)  # ~60 FPS

    def apply_neon_modulation(self, mod: Dict[str, Any]) -> None:
        self.state_name = mod.get("state", "ONLINE")
        self.primary_rgb = tuple(mod.get("primary", (168, 85, 247)))
        self.accent_rgb = tuple(mod.get("accent", (56, 189, 248)))
        self.glow_level = float(mod.get("glow", 0.85))
        self.ring_speed = float(mod.get("ring_speed", 1.0))
        self.glitch_level = float(mod.get("glitch", 0.03))
        self.brow_angle = float(mod.get("brow_angle", 6.0))
        self.pulse_hz = float(mod.get("pulse_hz", 0.5))
        self.state_label = mod.get("label", "ONLINE // NEON HIGH")
        self.scoff_active = bool(mod.get("scoff", False))

    def set_mouth_level(self, level: float, scoff: bool = False) -> None:
        self.mouth_level = max(0.0, min(1.0, float(level)))
        if scoff:
            self.scoff_active = True

    def set_scan_progress(self, pct: int) -> None:
        self.scan_progress = max(0, min(100, int(pct)))

    def set_visibility_mode(self, face_visible: bool, screensaver_side_blur: bool) -> None:
        self.target_face_opacity = 1.0 if face_visible else 0.0
        self.target_side_blur_alpha = 1.0 if (face_visible and screensaver_side_blur) else 0.0

    def set_mouse_normalized(self, nx: float, ny: float) -> None:
        self.parallax_x = max(-1.0, min(1.0, nx))
        self.parallax_y = max(-1.0, min(1.0, ny))

    def _tick(self) -> None:
        dt = 0.016
        self.t += dt
        # Smooth opacity & side-blur transitions
        self.face_opacity += (self.target_face_opacity - self.face_opacity) * 0.14
        self.side_blur_alpha += (self.target_side_blur_alpha - self.side_blur_alpha) * 0.10

        for p in self.particles:
            p["angle"] = (p["angle"] + p["speed"] * self.ring_speed * dt) % math.tau
            if self.state_name == "LEARNING":
                p["radius_mul"] = max(0.28, p["radius_mul"] - 0.18 * dt)
                if p["radius_mul"] <= 0.30:
                    p["radius_mul"] = random.uniform(0.75, 0.96)

        self.update()

    def paintEvent(self, event) -> None:
        if self.face_opacity <= 0.01 and self.side_blur_alpha <= 0.01:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        w, h = self.width(), self.height()
        cx, cy = w * 0.5, h * 0.5
        base_r = min(w, h) * 0.34

        pr, pg, pb = self.primary_rgb
        ar, ag, ab = self.accent_rgb

        # 1. Obsidian Ambient Backdrop + Side-Blur Screensaver Vignette
        if self.side_blur_alpha > 0.01:
            self._draw_screensaver_side_blur(painter, w, h, pr, pg, pb)
        elif self.face_opacity > 0.02:
            # Subtle central obsidian aura when pinned
            aura = QRadialGradient(cx, cy, base_r * 1.45)
            aura.setColorAt(0.0, QColor(12, 10, 24, int(195 * self.face_opacity)))
            aura.setColorAt(0.65, QColor(8, 8, 18, int(125 * self.face_opacity)))
            aura.setColorAt(1.0, QColor(4, 5, 12, 0))
            painter.fillRect(self.rect(), aura)

        if self.face_opacity <= 0.02:
            return

        painter.setOpacity(self.face_opacity)

        # Micro-glitch offset on IRRITATED / ANGRY / LOCKDOWN
        gx = 0.0
        if self.glitch_level > 0.05 and random.random() < self.glitch_level * 0.4:
            gx = random.uniform(-6.0, 6.0) * self.glitch_level

        # Floating breathing offset + cursor parallax
        breath = math.sin(self.t * math.tau * self.pulse_hz) * 5.0
        fcx = cx + self.parallax_x * 14.0 + gx
        fcy = cy + self.parallax_y * 10.0 + breath

        # 2. Five Concentric NEON HIGH Orbital Rings
        self._draw_orbital_rings(painter, fcx, fcy, base_r, pr, pg, pb, ar, ag, ab)

        # 3. 72 Orbiting Data Particles
        self._draw_particles(painter, fcx, fcy, base_r, pr, pg, pb, ar, ag, ab)

        # 4. Cybernetic ULTRON Face (Reference Overlay OR High-Precision Procedural Vector)
        self._draw_ultron_face(painter, fcx, fcy, base_r * 0.58, pr, pg, pb, ar, ag, ab)

        # 5. Lockdown Holographic Seal if Level 3
        if self.state_name == "LOCKDOWN":
            self._draw_lockdown_seal(painter, fcx, fcy, base_r * 0.8)

        # 6. Top Core State Halo Label
        painter.setFont(QFont("Consolas", 10, QFont.Bold))
        painter.setPen(QColor(ar, ag, ab, 225))
        label_rect = QRectF(fcx - 190, fcy - base_r * 1.08, 380, 26)
        painter.drawText(label_rect, Qt.AlignCenter, f"ULTRON v1.0 // {self.state_label}")

        painter.end()

    def _draw_screensaver_side_blur(self, painter: QPainter, w: int, h: int, pr: int, pg: int, pb: int) -> None:
        alpha = self.side_blur_alpha
        # Soft translucent dark veil across entire screen
        painter.fillRect(0, 0, w, h, QColor(5, 6, 14, int(155 * alpha)))

        # Left Frosted Side-Blur Gradient Vignette (28% width)
        side_w = int(w * 0.30)
        left_grad = QLinearGradient(0, 0, side_w, 0)
        left_grad.setColorAt(0.0, QColor(8, 6, 20, int(235 * alpha)))
        left_grad.setColorAt(0.55, QColor(pr // 5, pg // 5, pb // 5, int(175 * alpha)))
        left_grad.setColorAt(1.0, QColor(8, 6, 20, 0))
        painter.fillRect(0, 0, side_w, h, left_grad)

        # Right Frosted Side-Blur Gradient Vignette (28% width)
        right_grad = QLinearGradient(w, 0, w - side_w, 0)
        right_grad.setColorAt(0.0, QColor(8, 6, 20, int(235 * alpha)))
        right_grad.setColorAt(0.55, QColor(pr // 5, pg // 5, pb // 5, int(175 * alpha)))
        right_grad.setColorAt(1.0, QColor(8, 6, 20, 0))
        painter.fillRect(w - side_w, 0, side_w, h, right_grad)

        # Subtle frosted vertical neon edge accents
        edge_pen = QPen(QColor(pr, pg, pb, int(90 * alpha)), 2.0)
        painter.setPen(edge_pen)
        painter.drawLine(14, 40, 14, h - 40)
        painter.drawLine(w - 14, 40, w - 14, h - 40)

    def _draw_orbital_rings(
        self, painter: QPainter, cx: float, cy: float, r: float,
        pr: int, pg: int, pb: int, ar: int, ag: int, ab: int
    ) -> None:
        voice_boost = self.mouth_level * 14.0

        # Ring 1: Inner Core Ring (segmented glowing arcs)
        r1 = r * 0.68
        painter.save()
        painter.translate(cx, cy)
        painter.rotate((self.t * 28.0 * self.ring_speed) % 360.0)
        pen1 = QPen(QColor(ar, ag, ab, 210), 2.4)
        pen1.setCapStyle(Qt.RoundCap)
        painter.setPen(pen1)
        for seg in range(4):
            painter.drawArc(QRectF(-r1, -r1, r1 * 2, r1 * 2), seg * 90 * 16, 58 * 16)
        painter.restore()

        # Ring 2: Facial Data Ring (60 precision telemetry ticks)
        r2 = r * 0.78
        painter.save()
        painter.translate(cx, cy)
        painter.rotate((-self.t * 16.0 * self.ring_speed) % 360.0)
        for i in range(60):
            ang = math.radians(i * 6)
            tick_len = 10.0 if i % 5 == 0 else 4.5
            alpha = 210 if i % 5 == 0 else 95
            painter.setPen(QPen(QColor(pr, pg, pb, alpha), 1.6 if i % 5 == 0 else 1.0))
            x1, y1 = math.cos(ang) * r2, math.sin(ang) * r2
            x2, y2 = math.cos(ang) * (r2 + tick_len), math.sin(ang) * (r2 + tick_len)
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        painter.restore()

        # Ring 3: Orbit Particle Track Ring (fine dashed neon ring)
        r3 = r * 0.87
        pen3 = QPen(QColor(pr, pg, pb, 115), 1.2, Qt.DashLine)
        painter.setPen(pen3)
        painter.drawEllipse(QPointF(cx, cy), r3, r3)

        # Ring 4: Outer Holographic Voice-Reactive Bloom Ring
        r4 = r * 0.96 + voice_boost
        for layer, width_mul, alpha_val in [(1, 8.0, 32), (2, 4.0, 95), (3, 1.8, 225)]:
            p4 = QPen(QColor(pr, pg, pb, alpha_val), width_mul)
            painter.setPen(p4)
            painter.drawEllipse(QPointF(cx, cy), r4, r4)

        # Ring 5: Radar Scanner Ring (0-100% Malware Scan Telemetry Arc)
        r5 = r * 1.04
        pen5_bg = QPen(QColor(ar, ag, ab, 45), 2.5)
        painter.setPen(pen5_bg)
        painter.drawEllipse(QPointF(cx, cy), r5, r5)

        sweep_deg = 360.0 * (self.scan_progress / 100.0) if self.scan_progress > 0 else 48.0
        start_deg = (self.t * 75.0 * self.ring_speed) % 360.0
        pen5_fg = QPen(QColor(16, 185, 129, 230) if self.state_name == "SCANNING" else QColor(ar, ag, ab, 190), 3.2)
        pen5_fg.setCapStyle(Qt.RoundCap)
        painter.setPen(pen5_fg)
        painter.drawArc(QRectF(cx - r5, cy - r5, r5 * 2, r5 * 2), int(-start_deg * 16), int(-sweep_deg * 16))

    def _draw_particles(
        self, painter: QPainter, cx: float, cy: float, r: float,
        pr: int, pg: int, pb: int, ar: int, ag: int, ab: int
    ) -> None:
        painter.setPen(Qt.NoPen)
        for idx, p in enumerate(self.particles):
            px = cx + math.cos(p["angle"]) * (r * p["radius_mul"])
            py = cy + math.sin(p["angle"]) * (r * p["radius_mul"])
            col = QColor(ar, ag, ab, int(230 * p["alpha"])) if idx % 2 == 0 else QColor(pr, pg, pb, int(210 * p["alpha"]))
            painter.setBrush(QBrush(col))
            sz = p["size"]
            painter.drawEllipse(QPointF(px, py), sz, sz)

    def _draw_ultron_face(
        self, painter: QPainter, cx: float, cy: float, s: float,
        pr: int, pg: int, pb: int, ar: int, ag: int, ab: int
    ) -> None:
        # Optional local reference PNG clipped in circular neon frame
        if self.face_pixmap is not None:
            painter.save()
            clip = QPainterPath()
            clip.addEllipse(QPointF(cx, cy), s * 0.98, s * 1.05)
            painter.setClipPath(clip)
            target_rect = QRectF(cx - s, cy - s * 1.05, s * 2.0, s * 2.1)
            painter.setOpacity(self.face_opacity * 0.82)
            painter.drawPixmap(target_rect.toRect(), self.face_pixmap)
            painter.restore()

        # Deep Neon Core Radial Glow behind Armored Helmet
        core_glow = QRadialGradient(cx, cy, s * 1.15)
        core_glow.setColorAt(0.0, QColor(pr, pg, pb, int(110 * self.glow_level)))
        core_glow.setColorAt(0.6, QColor(ar, ag, ab, int(45 * self.glow_level)))
        core_glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setBrush(QBrush(core_glow))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QPointF(cx, cy), s * 1.12, s * 1.12)

        # Cybernetic Armored Cranium Silhouette (Dark Titanium + Neon Seam Lines)
        head_poly = QPolygonF([
            QPointF(cx, cy - s * 0.96),
            QPointF(cx + s * 0.56, cy - s * 0.72),
            QPointF(cx + s * 0.76, cy - s * 0.14),
            QPointF(cx + s * 0.64, cy + s * 0.44),
            QPointF(cx + s * 0.34, cy + s * 0.88),
            QPointF(cx, cy + s * 0.98),
            QPointF(cx - s * 0.34, cy + s * 0.88),
            QPointF(cx - s * 0.64, cy + s * 0.44),
            QPointF(cx - s * 0.76, cy - s * 0.14),
            QPointF(cx - s * 0.56, cy - s * 0.72),
        ])
        head_grad = QLinearGradient(cx, cy - s, cx, cy + s)
        head_grad.setColorAt(0.0, QColor(30, 32, 48, 225))
        head_grad.setColorAt(0.5, QColor(18, 19, 32, 235))
        head_grad.setColorAt(1.0, QColor(10, 11, 20, 240))
        painter.setBrush(QBrush(head_grad))
        painter.setPen(QPen(QColor(pr, pg, pb, 220), 2.2))
        painter.drawPolygon(head_poly)

        # Side Cheek Armor Fins & Forehead Neural Crest
        seam_pen = QPen(QColor(ar, ag, ab, 175), 1.6)
        painter.setPen(seam_pen)
        painter.drawLine(QPointF(cx, cy - s * 0.94), QPointF(cx, cy - s * 0.42))
        painter.drawLine(QPointF(cx - s * 0.28, cy - s * 0.82), QPointF(cx - s * 0.14, cy - s * 0.40))
        painter.drawLine(QPointF(cx + s * 0.28, cy - s * 0.82), QPointF(cx + s * 0.14, cy - s * 0.40))

        # Cheekbone Vent Lines
        painter.setPen(QPen(QColor(pr, pg, pb, 165), 1.5))
        painter.drawLine(QPointF(cx - s * 0.66, cy + s * 0.14), QPointF(cx - s * 0.38, cy + s * 0.38))
        painter.drawLine(QPointF(cx + s * 0.66, cy + s * 0.14), QPointF(cx + s * 0.38, cy + s * 0.38))

        # Glowing Angular Cybernetic Eyes (with Parallax + Expressive Brow Angle + Scoff Sneer)
        eye_ox = self.parallax_x * 6.0
        eye_oy = self.parallax_y * 4.0
        brow_drop = (self.brow_angle / 25.0) * (s * 0.10)
        scoff_asym = (s * 0.06) if self.scoff_active else 0.0

        for side in (-1, 1):
            ex = cx + side * s * 0.30 + eye_ox
            ey = cy - s * 0.12 + eye_oy
            inner_y = ey + brow_drop + (scoff_asym if side == 1 else -scoff_asym * 0.4)

            eye_poly = QPolygonF([
                QPointF(ex - side * s * 0.16, inner_y),
                QPointF(ex + side * s * 0.18, ey - s * 0.08),
                QPointF(ex + side * s * 0.12, ey + s * 0.08),
                QPointF(ex - side * s * 0.12, ey + s * 0.06),
            ])

            # Outer eye bloom
            eye_glow = QRadialGradient(ex, ey, s * 0.26)
            eye_glow.setColorAt(0.0, QColor(255, 255, 255, 240))
            eye_glow.setColorAt(0.35, QColor(pr, pg, pb, 225))
            eye_glow.setColorAt(1.0, QColor(pr, pg, pb, 0))
            painter.setBrush(QBrush(eye_glow))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QPointF(ex, ey), s * 0.24, s * 0.16)

            # Crisp glowing eye core
            painter.setBrush(QBrush(QColor(255, 245, 255, 245)))
            painter.setPen(QPen(QColor(ar, ag, ab, 230), 1.4))
            painter.drawPolygon(eye_poly)

        # 11-Bar Animated Mouth Grid Lip-Sync (ULTRON Jaw Vocalizer)
        mouth_w = s * 0.86
        mouth_y = cy + s * 0.42
        num_bars = 11
        spacing = mouth_w / num_bars
        start_x = cx - mouth_w * 0.5 + spacing * 0.5

        # Glowing jaw cavity
        jaw_glow = QRadialGradient(cx, mouth_y, s * 0.45)
        jaw_alpha = int(85 + 150 * self.mouth_level)
        jaw_glow.setColorAt(0.0, QColor(pr, pg, pb, jaw_alpha))
        jaw_glow.setColorAt(1.0, QColor(pr, pg, pb, 0))
        painter.setBrush(QBrush(jaw_glow))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QPointF(cx, mouth_y), s * 0.44, s * 0.22)

        for i in range(num_bars):
            bx = start_x + i * spacing
            center_weight = 1.0 - abs(i - (num_bars - 1) / 2.0) / ((num_bars + 1) / 2.0)
            idle_hum = 0.14 + 0.08 * math.sin(self.t * 3.5 + i * 0.6)
            if self.mouth_level > 0.03:
                wave = abs(math.sin(self.t * 18.0 + i * 0.85))
                bar_val = (0.22 + 0.78 * self.mouth_level * (0.55 + 0.45 * wave)) * (0.55 + 0.45 * center_weight)
            else:
                bar_val = idle_hum * (0.5 + 0.5 * center_weight)

            bar_h = max(4.0, s * 0.36 * bar_val)
            bar_w = max(3.0, spacing * 0.48)
            rect = QRectF(bx - bar_w * 0.5, mouth_y - bar_h * 0.5, bar_w, bar_h)

            bar_col = QColor(255, 240, 255, 245) if bar_val > 0.55 else QColor(ar, ag, ab, 215)
            painter.setBrush(QBrush(bar_col))
            painter.setPen(QPen(QColor(pr, pg, pb, 200), 0.9))
            painter.drawRoundedRect(rect, 2.0, 2.0)

        # Subtle vertical holographic scanline sweep
        scan_y = cy - s + ((self.t * 90.0) % (s * 2.0))
        painter.setPen(QPen(QColor(ar, ag, ab, 45), 1.5))
        painter.drawLine(QPointF(cx - s * 0.65, scan_y), QPointF(cx + s * 0.65, scan_y))

    def _draw_lockdown_seal(self, painter: QPainter, cx: float, cy: float, r: float) -> None:
        painter.setPen(QPen(QColor(239, 68, 68, 220), 3.0))
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(QRectF(cx - 24, cy - 6, 48, 36))
        painter.drawArc(QRectF(cx - 16, cy - 26, 32, 34), 0, 180 * 16)
        painter.setFont(QFont("Consolas", 11, QFont.Bold))
        painter.drawText(QRectF(cx - 140, cy + 44, 280, 24), Qt.AlignCenter, "LOCKDOWN // COOLDOWN ACTIVE")
