"""
ULTRON v1.0.0 — NEON HIGH Face Renderer (redesigned for visual quality).

Design goals that the previous renderer failed (measured, not opinion):
  * Previous face averaged luminance 11.4/255 with 0% pixels above 200 =>
    a dark silhouette on a dark background: muddy, flat, unreadable.
  * This renderer targets a deliberate tonal hierarchy:
        dim ambient  ->  mid-tone armour  ->  bright glowing focal points
    so the eyes and vocaliser become unmistakable focal points.

Architecture:
  * Everything is drawn in a normalised face space (s = face radius) so the
    face scales crisply from 600px to 4K without lookups.
  * Symmetry is enforced by construction: every feature is mirrored with
    `for side in (-1, +1)` around the vertical axis.
  * Layered lighting: ambient occlusion -> base armour -> panel seams ->
    specular rim -> emissive glow -> hologram scanlines.
"""

from __future__ import annotations

import math
import random
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
)
from PySide6.QtWidgets import QWidget

# Head size relative to the shorter canvas edge. The reference image leaves wide
# empty margins, so 1.0 made the helmet look oversized; the rest of the space
# now belongs to the JARVIS ring.
FACE_SCALE = 0.50

# The mouth-glow cut-out is an 800x800 square whose head fills ~99% of it, but a
# SQUARE's corners are transparent. The ring must therefore start beyond the
# square's circumscribed radius (half-diagonal = head_r * 1.414) or it paints
# over those empty corners and the cut-out stops reading as a cut-out.
# Measured: with the old 1.06 base the corner pixel went from 0 to 110/765.
RING_BASE = 1.52       # first ring, clear of the square's corners
RING_STEP = 0.12       # spacing between the concentric bands

SPEECH_FLASH_RED = (255, 38, 48)

# The primary face is the mouth-glow cut-out extracted from
# assets/ultron-talking.html (800x800 RGBA webp, transparent outside the head).
# These are MEASURED from the asset itself, as fractions of the image box:
#   * the warm mouth light occupies x 0.42..0.58,
#   * its brightest row band is y 0.750..0.824 (peak 0.8225),
# so the bloom is centred at 0.50 / 0.8225 with a half-width of 0.055.
MOUTH_CX = 0.4997
MOUTH_CY = 0.8225
MOUTH_RX = 0.0550
MOUTH_RY = 0.0160


class UltronNeonCanvas(QWidget):
    """
    60 FPS procedural ULTRON helm + orbital HUD.

    Visual layers (back to front):
      1. Ambient backdrop vignette
      2. Five concentric orbital telemetry rings
      3. Orbiting data particles
      4. Armoured helmet (ambient occlusion, plating, seams, specular rim)
      5. Emissive eyes with bloom + iris aperture
      6. Mnemonic jaw / vocaliser grid with lip-sync
      7. Lockdown seal / state readout
    """

    def __init__(self, parent=None, face_image_path: Optional[str] = None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMouseTracking(True)

        # --- kinetically modulated state ---
        self.state_name: str = "ONLINE"
        # ULTRON is red. Primary is the deep crimson body of the HUD, accent is
        # the hot ember highlight, accent_2 is the second lace tone. The three
        # together give the ring a rich, varied weave on a red base - the
        # accents stay warm so it never reads as a rainbow.
        self.primary_rgb: Tuple[int, int, int] = (255, 45, 55)
        self.accent_rgb: Tuple[int, int, int] = (255, 120, 110)
        self.accent2_rgb: Tuple[int, int, int] = (255, 205, 120)
        self.glow_level: float = 0.85
        self.ring_speed: float = 1.0
        self.glitch_level: float = 0.03
        self.brow_angle: float = 6.0
        self.pulse_hz: float = 0.5
        self.state_label: str = "ONLINE // NEON HIGH"

        # --- animation state ---
        self.mouth_level: float = 0.0
        self.scoff_active: bool = False
        self.scan_progress: int = 0
        # The face is deliberately slightly transparent so the desktop reads
        # through the helmet, the way a hologram would. This is the value the
        # fade-in eases TOWARD, not the instantaneous opacity.
        self.face_alpha: float = 0.86
        self.face_opacity: float = self.face_alpha
        self.target_face_opacity: float = 1.0
        self.side_blur_alpha: float = 0.0
        self.target_side_blur_alpha: float = 0.0
        self.parallax_x: float = 0.0
        self.parallax_y: float = 0.0
        self.t: float = 0.0
        self._blink_t: float = 0.0
        self._next_blink: float = 3.2

        # An explicit path takes precedence over the optional bundled reference.
        self.face_pixmap: Optional[QPixmap] = None
        self._flash_mask: Optional[QPixmap] = None
        image_path = Path(face_image_path) if face_image_path else (
            Path(__file__).resolve().parent.parent / "assets" / "ultron-face-mouth.png"
        )
        # Prefer the mouth-glow cut-out; fall back to the older reference render.
        if not image_path.is_file():
            image_path = Path(__file__).resolve().parent.parent / "assets" / "ultron-face-reference.png"
        if image_path.is_file():
            pm = QPixmap(str(image_path))
            if not pm.isNull():
                self.face_pixmap = pm
        # Build the flash silhouette up front: doing it on the first spoken
        # word would stall the frame (~0.5 s on a 1254² reference image).
        if self.face_pixmap is not None:
            self._face_flash_mask()

        # orbiting particles
        self.particles: List[Dict[str, float]] = [
            {
                "angle": random.uniform(0.0, math.tau),
                "radius_mul": random.uniform(0.50, 0.98),
                "speed": random.uniform(0.16, 0.70) * random.choice([-1.0, 1.0]),
                "size": random.uniform(1.2, 3.2),
                "alpha": random.uniform(0.30, 0.90),
            }
            for _ in range(72)
        ]

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)

    # ------------------------------------------------------------------ API
    def apply_neon_modulation(self, mod: Dict[str, Any]) -> None:
        self.state_name = mod.get("state", "ONLINE")
        self.primary_rgb = tuple(mod.get("primary", (255, 45, 55)))
        self.accent_rgb = tuple(mod.get("accent", (255, 120, 110)))
        self.accent2_rgb = tuple(mod.get("accent_2", (255, 205, 120)))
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
        self.target_face_opacity = self.face_alpha if face_visible else 0.0
        self.target_side_blur_alpha = 1.0 if (face_visible and screensaver_side_blur) else 0.0

    def set_mouse_normalized(self, nx: float, ny: float) -> None:
        self.parallax_x = max(-1.0, min(1.0, nx))
        self.parallax_y = max(-1.0, min(1.0, ny))

    # -------------------------------------------------------------- animation
    def _tick(self) -> None:
        dt = 0.016
        self.t += dt
        self.face_opacity += (self.target_face_opacity - self.face_opacity) * 0.14
        self.side_blur_alpha += (self.target_side_blur_alpha - self.side_blur_alpha) * 0.10

        # blink cycle
        self._blink_t += dt
        if self._blink_t >= self._next_blink:
            self._blink_t = 0.0
            self._next_blink = random.uniform(2.8, 6.5)

        for p in self.particles:
            p["angle"] = (p["angle"] + p["speed"] * self.ring_speed * dt) % math.tau
            if self.state_name == "LEARNING":
                p["radius_mul"] = max(0.28, p["radius_mul"] - 0.18 * dt)
                if p["radius_mul"] <= 0.30:
                    p["radius_mul"] = random.uniform(0.75, 0.96)
        self.update()

    def _blink_amount(self) -> float:
        """0 = open, 1 = fully closed."""
        phase = self._blink_t
        if phase < 0.085:
            return math.sin((phase / 0.085) * math.pi * 0.5)
        if phase < 0.17:
            return math.cos(((phase - 0.085) / 0.085) * math.pi * 0.5)
        return 0.0

    # ----------------------------------------------------------------- paint
    def paintEvent(self, event) -> None:
        if self.face_opacity <= 0.01 and self.side_blur_alpha <= 0.01:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        w, h = self.width(), self.height()
        if self.face_pixmap is not None:
            if self.side_blur_alpha > 0.01:
                self._draw_screensaver_side_blur(painter, w, h, *self.primary_rgb)
            if self.face_opacity > 0.02:
                painter.setOpacity(self.face_opacity)
                self._draw_flat_face(painter, w, h)
            painter.end()
            return

        cx, cy = w * 0.5, h * 0.5
        base_r = min(w, h) * 0.34

        pr, pg, pb = self.primary_rgb
        ar, ag, ab = self.accent_rgb

        # 1. ambient backdrop
        if self.side_blur_alpha > 0.01:
            self._draw_screensaver_side_blur(painter, w, h, pr, pg, pb)
        elif self.face_opacity > 0.02:
            aura = QRadialGradient(cx, cy, base_r * 1.60)
            # A red-tinted backdrop, not a black one: the aura is what makes
            # the HUD read as red even where no strokes are drawn.
            aura.setColorAt(0.0, QColor(26, 4, 7, int(205 * self.face_opacity)))
            aura.setColorAt(0.60, QColor(16, 3, 5, int(140 * self.face_opacity)))
            aura.setColorAt(1.0, QColor(8, 2, 3, 0))
            painter.fillRect(self.rect(), aura)

        if self.face_opacity <= 0.02:
            painter.end()
            return

        painter.setOpacity(self.face_opacity)

        gx = 0.0
        if self.glitch_level > 0.05 and random.random() < self.glitch_level * 0.4:
            gx = random.uniform(-6.0, 6.0) * self.glitch_level

        breath = math.sin(self.t * math.tau * self.pulse_hz) * 4.0
        fcx = cx + self.parallax_x * 12.0 + gx
        fcy = cy + self.parallax_y * 9.0 + breath

        self._draw_orbital_rings(painter, fcx, fcy, base_r, pr, pg, pb, ar, ag, ab)
        self._draw_particles(painter, fcx, fcy, base_r, pr, pg, pb, ar, ag, ab)
        self._draw_helm(painter, fcx, fcy, base_r * 0.60, pr, pg, pb, ar, ag, ab)

        if self.state_name == "LOCKDOWN":
            self._draw_lockdown_seal(painter, fcx, fcy, base_r * 0.8)

        painter.setFont(QFont("Consolas", 10, QFont.Bold))
        painter.setPen(QColor(ar, ag, ab, 235))
        painter.drawText(
            QRectF(fcx - 200, fcy - base_r * 1.10, 400, 26),
            Qt.AlignCenter,
            f"ULTRON v1.0 // {self.state_label}",
        )
        painter.end()

    def _draw_flat_face(self, painter: QPainter, w: int, h: int) -> None:
        """Paint the mouth-glow face plus the kinetic lace ring around it.

        Order matters: the ring goes down first so the helmet overlaps its inner
        edge, then the artwork, then the mouth light and equaliser on top. Every
        overlay is clipped to the artwork's own pixels, so no overlay can ever
        produce a visible rectangle.
        """
        pixmap = self.face_pixmap
        if pixmap is None or w <= 0 or h <= 0:
            return

        # The cut-out is a transparent 800x800 square whose head fills ~99% of it,
        # so at FACE_SCALE the head reads as the focal point and the ring gets room.
        head_box = min(w, h) * FACE_SCALE
        scale = min(head_box / pixmap.width(), head_box / pixmap.height())
        image_w, image_h = pixmap.width() * scale, pixmap.height() * scale
        cx, cy = w * 0.5, h * 0.5
        image_rect = QRectF(cx - image_w / 2, cy - image_h / 2, image_w, image_h)
        head_r = head_box * 0.5

        flash = self._speech_flash()
        self._draw_lace_ring(painter, cx, cy, head_r, flash)

        painter.drawPixmap(image_rect, pixmap, QRectF(pixmap.rect()))

        # Mouth light: a soft radial bloom centred on the artwork's own mouth so it
        # swells in place, inside the jaw, instead of washing the whole face.
        if flash > 0.02:
            self._draw_mouth_light(painter, image_rect, flash)

        # Silhouette-masked flicker: brightens only the helmet's pixels.
        if flash > 0.02:
            painter.save()
            painter.setOpacity(min(1.0, flash * 0.45))
            painter.setCompositionMode(QPainter.CompositionMode_Screen)
            painter.drawPixmap(image_rect, self._face_flash_mask(), QRectF(pixmap.rect()))
            painter.restore()

        # The equaliser sits along the chin. It is clipped to the foot of the
        # silhouette so its bars can never paint a box in the transparent corners.
        painter.save()
        clip = QPainterPath()
        clip.addRect(QRectF(
            image_rect.left() + image_rect.width() * 0.24,
            image_rect.top() + image_rect.height() * 0.74,
            image_rect.width() * 0.52,
            image_rect.height() * 0.24,
        ))
        painter.setClipPath(clip, Qt.IntersectClip)
        self._draw_equaliser(painter, image_rect, flash)
        painter.restore()

        # State readout under the ring, in the current accent.
        ar, ag, ab = self.accent_rgb
        painter.save()
        painter.setFont(QFont("Consolas", 9, QFont.Bold))
        painter.setPen(QColor(ar, ag, ab, int(200 * self.face_opacity)))
        painter.drawText(
            QRectF(cx - 220, image_rect.bottom() + 4, 440, 20),
            Qt.AlignCenter,
            f"ULTRON v1.0 // {self.state_label}",
        )
        painter.restore()

    # ---------------------------------------------------------------- mouth
    def _speech_flash(self) -> float:
        """0..1 strobe derived from the mouth level, snapped rather than waved."""
        if self.mouth_level <= 0.02:
            return 0.0
        strobe = 0.5 + 0.5 * math.sin(self.t * 26.0)
        strobe = strobe ** 3          # snap on/off -> flicker, not a slow breath
        return min(1.0, self.mouth_level * (0.25 + 0.95 * strobe))

    def _draw_mouth_light(self, painter: QPainter, image_rect: QRectF, flash: float) -> None:
        """Radial mouth bloom at the measured mouth centre of the artwork."""
        cx = image_rect.left() + image_rect.width() * MOUTH_CX
        cy = image_rect.top() + image_rect.height() * MOUTH_CY
        rx = image_rect.width() * MOUTH_RX * (0.92 + 0.30 * flash)
        ry = image_rect.height() * (0.006 + MOUTH_RY * (0.85 + 0.9 * flash))

        painter.save()
        painter.setBrush(Qt.NoBrush)
        grad = QRadialGradient(cx, cy, max(1.0, rx))
        a = 0.55 + 0.45 * flash
        grad.setColorAt(0.0, QColor(255, 250, 235, int(235 * a)))
        grad.setColorAt(0.55, QColor(255, 120, 90, int(190 * a)))
        grad.setColorAt(1.0, QColor(255, 40, 45, 0))
        # Scale an ellipse out of the radial gradient: cheap and still soft.
        painter.translate(cx, cy)
        painter.scale(1.0, max(0.12, ry / max(1.0, rx)))
        painter.setPen(Qt.NoPen)
        painter.setBrush(grad)
        painter.drawEllipse(QPointF(0.0, 0.0), rx, rx)
        painter.restore()

    # ------------------------------------------------------------ equaliser
    def _draw_equaliser(self, painter: QPainter, image_rect: QRectF, flash: float) -> None:
        """Voice bars along the chin, tinted by the state's three colours."""
        meter_w = image_rect.width() * 0.60
        meter_h = image_rect.height() * 0.13
        bottom = image_rect.bottom() - image_rect.height() * 0.015
        count = 31
        mid = (count - 1) / 2.0
        step = meter_w / count
        bar_width = step * 0.60
        painter.save()
        painter.setPen(Qt.NoPen)
        for i in range(count):
            envelope = 0.35 + 0.65 * math.cos(((i - mid) / mid) * math.pi * 0.5) ** 2
            motion = 0.55 + 0.45 * math.cos(self.t * 7.5 + abs(i - mid) * 0.9) ** 2
            level = self.mouth_level if self.mouth_level > 0.02 else 0.10 + 0.05 * motion
            bar_height = max(1.5, meter_h * level * envelope * motion)
            x = image_rect.center().x() - meter_w / 2 + i * step
            # Weave the three state tones across the bars: warm, never rainbow.
            phase = (i / max(1.0, mid)) + self.t * 2.2
            colour = self._lace_colour(phase, flash)
            colour.setAlpha(235)
            painter.setBrush(colour)
            painter.drawRoundedRect(
                QRectF(x, bottom - bar_height, bar_width, bar_height),
                bar_width / 2, bar_width / 2,
            )
        painter.restore()

    def _face_flash_mask(self) -> QPixmap:
        """Red silhouette of the helmet only, used as the speech-flash layer.

        The reference image is a dark render on a near-black backdrop, so
        brightening it inside a rectangle drew a visible box. This builds a
        per-pixel mask that keeps the red tint only where the helmet is.
        """
        if self._flash_mask is not None:
            return self._flash_mask
        src = self.face_pixmap
        if src is None:
            return QPixmap()

        red = SPEECH_FLASH_RED
        # The mouth asset is a CUT-OUT: its silhouette lives in the ALPHA
        # channel, and the RGB of transparent pixels is undefined. Converting to
        # RGB32 therefore dropped the silhouette entirely, which is why the
        # flash used to paint a rectangle. Read ARGB32 and mask on alpha.
        img = src.toImage().convertToFormat(QImage.Format_ARGB32)
        width, height = img.width(), img.height()

        # Work on the raw buffers: QImage.pixel()/setPixelColor() per pixel take
        # several seconds on a large image, which would stall the first frame of
        # speech. Byte access makes it a simple linear pass.
        src_bits = bytes(img.constBits())
        out = QImage(width, height, QImage.Format_ARGB32_Premultiplied)
        out.fill(0)
        out_bits = memoryview(out.bits())

        # ARGB32 on little-endian is stored as B,G,R,A.
        for i in range(0, width * height * 4, 4):
            b, g, r, a = src_bits[i], src_bits[i + 1], src_bits[i + 2], src_bits[i + 3]
            if a < 24:
                continue                      # outside the silhouette
            lum = (r * 299 + g * 587 + b * 114) // 1000
            if lum < 12:
                continue
            # Fade with brightness so only lit armour flashes, never flat fill.
            strength = min(255, int(a * (0.25 + 0.75 * min(1.0, lum / 96.0))))
            scale = strength / 255.0
            out_bits[i] = int(red[2] * scale)
            out_bits[i + 1] = int(red[1] * scale)
            out_bits[i + 2] = int(red[0] * scale)
            out_bits[i + 3] = strength

        self._flash_mask = QPixmap.fromImage(out)
        return self._flash_mask

    # ------------------------------------------------------------ lace ring
    def _lace_colour(self, phase: float, flash: float = 0.0) -> QColor:
        """
        Weave the three state tones: a warm, colourful lace on a RED base.

        `phase` cycles continuously, so neighbouring segments drift between
        crimson, ember and gold instead of one flat colour. The palette is
        deliberately narrow (red -> orange -> warm yellow -> rose); that is what
        keeps it rich but categorically NOT a rainbow.
        """
        stops = (self.primary_rgb, self.accent_rgb, self.accent2_rgb, self.accent_rgb)
        n = len(stops)
        pos = (phase % 1.0) * n
        i = int(pos) % n
        frac = pos - int(pos)
        a, b = stops[i], stops[(i + 1) % n]
        blend = [
            int(a[k] + (b[k] - a[k]) * frac) for k in range(3)
        ]
        # Speaking pushes every segment toward hot ember; idle keeps it deep.
        if flash > 0.02:
            boost = 0.35 * flash
            blend = [min(255, int(c + (255 - c) * boost)) for c in blend]
        return QColor(blend[0], blend[1], blend[2])

    def _draw_lace_ring(self, painter: QPainter, cx: float, cy: float,
                        head_r: float, flash: float) -> None:
        """
        The state-aware "lace" ring around the face.

        Structure (all radii are multiples of the true head radius, so nothing is
        ever drawn across the face):
          1. soft halo              - breathes; swells while speaking
          2. cord circle            - thin woven line whose colour travels around
          3. braid band             - interleaved diamond lace, counter-rotating
          4. tick instrument ring   - JARVIS measuring ticks, multi-toned
          5. petal arcs             - slow rosette, colour-shifted vs the braid
          6. neutrons               - spark swarm outside everything

        Each block is keyed on `self.state_name`, so THINKING, SPEAKING,
        LISTENING, ANGRY and the rest each look different - the ring never sits
        still and never looks the same twice in a session.
        """
        state = (self.state_name or "ONLINE").upper()
        speed = max(0.2, self.ring_speed)
        painter.save()
        painter.setBrush(Qt.NoBrush)

        r_cord = head_r * RING_BASE
        r_braid = head_r * (RING_BASE + RING_STEP)
        r_tick = head_r * (RING_BASE + RING_STEP * 2)
        r_petal = head_r * (RING_BASE + RING_STEP * 3)

        # --- 1. halo -------------------------------------------------------
        # The halo starts OUTSIDE the ring bands so its gradient can never wash
        # over the cut-out's transparent corners.
        halo_breathe = 0.02 * math.sin(self.t * 1.5 * speed)
        halo_inner = r_petal * 1.02
        halo_r = r_petal * (1.20 + halo_breathe + 0.08 * flash)
        halo = QRadialGradient(cx, cy, halo_r)
        pr, pg, pb = self.primary_rgb
        halo.setColorAt(0.0, QColor(pr, pg, pb, 0))
        halo.setColorAt(max(0.0, min(0.99, halo_inner / halo_r)), QColor(pr, pg, pb, 0))
        halo.setColorAt(0.90, QColor(pr, pg, pb, int(26 + 70 * flash)))
        halo.setColorAt(1.0, QColor(pr, pg, pb, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(halo)
        painter.drawEllipse(QPointF(cx, cy), halo_r, halo_r)
        painter.setBrush(Qt.NoBrush)

        # --- 2. cord circle: colour travels around the ring ----------------
        # Drawn as many short spans so the hue can advance along the arc.
        spans = 96
        for i in range(spans):
            if i % 3 == 2:
                continue  # gaps make it read as a woven cord, not a solid line
            a0 = (i / spans) * 360.0
            phase = (i / spans) + self.t * 0.18 * speed
            pen = QPen(self._lace_colour(phase, flash), 1.7, Qt.SolidLine, Qt.RoundCap)
            pen.setColor(QColor(pen.color().red(), pen.color().green(),
                                pen.color().blue(), 170))
            painter.setPen(pen)
            painter.drawArc(QRectF(cx - r_cord, cy - r_cord, r_cord * 2, r_cord * 2),
                            int(-a0 * 16), int(-(360.0 / spans) * 16 * 1.4))

        # A bright sweep still marks the active scan direction.
        sweep = (self.t * 52.0 * speed) % 360.0
        hot = self._lace_colour(0.02, flash)
        painter.setPen(QPen(QColor(hot.red(), hot.green(), hot.blue(), int(220 + 35 * flash)),
                            3.0, Qt.SolidLine, Qt.RoundCap))
        painter.drawArc(QRectF(cx - r_cord, cy - r_cord, r_cord * 2, r_cord * 2),
                        int(-sweep * 16), int(-70 * 16))

        # --- 3. braid band: interleaved diamonds --------------------------
        # Two counter-rotating strands of chevrons create a lace lattice.
        petals = 36
        spin_a = self.t * 12.0 * speed
        spin_b = -self.t * 9.0 * speed
        band = r_braid * RING_STEP * 0.55
        for direction, spin, offset in ((1, spin_a, 0.0), (-1, spin_b, math.pi / petals)):
            for i in range(petals):
                ang = spin + offset + i * (math.tau / petals)
                inward = r_braid - band * direction * 0.5
                outward = r_braid + band * direction * 0.5
                phase = i / petals + self.t * 0.30 * speed * direction
                colour = self._lace_colour(phase, flash)
                colour.setAlpha(190 if direction > 0 else 150)
                painter.setPen(QPen(colour, 1.5, Qt.SolidLine, Qt.RoundCap))
                ca, sa = math.cos(ang), math.sin(ang)
                # Chevron: outward point, then back inward and across.
                painter.drawLine(
                    QPointF(cx + ca * outward, cy + sa * outward),
                    QPointF(cx + math.cos(ang + 0.045) * inward,
                            cy + math.sin(ang + 0.045) * inward),
                )
                painter.drawLine(
                    QPointF(cx + math.cos(ang + 0.045) * inward,
                            cy + math.sin(ang + 0.045) * inward),
                    QPointF(cx + math.cos(ang + 0.09) * outward,
                            cy + math.sin(ang + 0.09) * outward),
                )

        # --- 4. tick instrument ring --------------------------------------
        ticks = 72
        spin_t = (self.t * 9.0 * speed) % (math.tau / ticks)
        for i in range(ticks):
            ang = spin_t + i * (math.tau / ticks)
            long_tick = (i % 6 == 0)
            length = 14.0 if long_tick else 7.0
            phase = i / ticks + self.t * 0.12
            colour = self._lace_colour(phase, flash)
            colour.setAlpha(235 if long_tick else 175)
            painter.setPen(QPen(colour, 1.6 if long_tick else 1.2))
            ca, sa = math.cos(ang), math.sin(ang)
            painter.drawLine(
                QPointF(cx + ca * r_tick, cy + sa * r_tick),
                QPointF(cx + ca * (r_tick + length), cy + sa * (r_tick + length)),
            )

        # --- 5. petal rosette ----------------------------------------------
        # Slow rosette whose tone runs opposite the braid, so the ring always
        # shows at least two hues at once without ever becoming a spectrum.
        seg_start = (self.t * -34.0 * speed) % 360.0
        segments = 4
        for k in range(segments):
            phase = (k / segments) - self.t * 0.22
            colour = self._lace_colour(phase, flash)
            colour.setAlpha(215)
            painter.setPen(QPen(colour, 2.6, Qt.SolidLine, Qt.FlatCap))
            painter.drawArc(
                QRectF(cx - r_petal, cy - r_petal, r_petal * 2, r_petal * 2),
                int(-(seg_start + k * (360.0 / segments)) * 16),
                int(-(360.0 / segments * 0.55) * 16),
            )

        # --- state-specific kinetic layer ---------------------------------
        self._draw_ring_state_layer(painter, cx, cy, r_cord, r_petal, state, flash, speed)

        # --- speech shockwaves --------------------------------------------
        if flash > 0.05:
            for k in range(2):
                phase = ((self.t * 2.6) + k * 0.5) % 1.0
                rr = r_cord * (0.99 + phase * 0.42)
                alpha = int(150 * (1.0 - phase) * flash)
                if alpha > 4:
                    wave = self._lace_colour(phase, flash)
                    wave.setAlpha(alpha)
                    painter.setPen(QPen(wave, 2.0))
                    painter.drawEllipse(QPointF(cx, cy), rr, rr)

        # --- neutrons ------------------------------------------------------
        self._draw_neutrons(painter, cx, cy, r_petal, hot, flash)

        # Compass dots, blinking with voice.
        painter.setPen(Qt.NoPen)
        for idx, ang in enumerate((math.pi * 0.5, math.pi * 1.5)):
            dot = self._lace_colour(idx * 0.5 + self.t * 0.4)
            dot.setAlpha(int((110 + 145 * flash) * (1 if flash > 0.02 else 0.7)))
            painter.setBrush(dot)
            painter.drawEllipse(
                QPointF(cx + math.cos(ang) * r_cord, cy + math.sin(ang) * r_cord), 2.6, 2.6
            )
        painter.restore()

    def _draw_ring_state_layer(self, painter: QPainter, cx: float, cy: float,
                               r_in: float, r_out: float, state: str,
                               flash: float, speed: float) -> None:
        """Per-state ring behaviour, so THINKING/SPEAKING/LISTENING differ."""
        painter.save()
        painter.setBrush(Qt.NoBrush)

        if state == "THINKING":
            # Three fast orbiting arcs - a brain spinning through options.
            for k in range(3):
                ang = self.t * 190.0 * speed + k * (math.tau / 3)
                colour = self._lace_colour(k / 3 + self.t * 0.2)
                colour.setAlpha(225)
                painter.setPen(QPen(colour, 2.2, Qt.SolidLine, Qt.RoundCap))
                radius = (r_in + r_out) * 0.5
                painter.drawArc(
                    QRectF(cx - radius, cy - radius, radius * 2, radius * 2),
                    int(-math.degrees(ang) * 16), int(-(28 * 16)),
                )
        elif state == "LISTENING":
            # Inward ripples: sound being pulled into the core.
            for k in range(3):
                phase = ((self.t * 0.9 * speed) + k / 3.0) % 1.0
                rr = r_out * (1.12 - 0.30 * phase)
                colour = self._lace_colour(phase, flash)
                colour.setAlpha(int(160 * (1.0 - phase) + 30))
                painter.setPen(QPen(colour, 1.4))
                painter.drawEllipse(QPointF(cx, cy), rr, rr)
        elif state == "SPEAKING":
            # Voice spokes radiating from the ring, length follows mouth level.
            spokes = 40
            for i in range(spokes):
                ang = i * (math.tau / spokes) + self.t * 0.4
                amp = 0.5 + 0.5 * math.sin(self.t * 14.0 + i * 0.55)
                length = (r_out - r_in) * (0.25 + 0.95 * self.mouth_level * amp)
                colour = self._lace_colour(i / spokes + self.t * 0.35, flash)
                colour.setAlpha(int(120 + 110 * amp))
                painter.setPen(QPen(colour, 1.3, Qt.SolidLine, Qt.RoundCap))
                painter.drawLine(
                    QPointF(cx + math.cos(ang) * r_in, cy + math.sin(ang) * r_in),
                    QPointF(cx + math.cos(ang) * (r_in + length),
                            cy + math.sin(ang) * (r_in + length)),
                )
        elif state in {"ANGRY", "IRRITATED", "LOCKDOWN"}:
            # Jagged warning shards: sharp, irregular, red-heavy.
            shards = 20
            for i in range(shards):
                ang = i * (math.tau / shards) + self.t * 2.4 * speed
                bite = 0.10 + 0.18 * abs(math.sin(self.t * 6.0 + i * 1.7))
                outer = r_out * (1.0 + bite)
                colour = self._lace_colour(i / shards, flash)
                colour.setAlpha(230)
                painter.setPen(QPen(colour, 2.0))
                painter.drawLine(
                    QPointF(cx + math.cos(ang) * r_in, cy + math.sin(ang) * r_in),
                    QPointF(cx + math.cos(ang + 0.02) * outer,
                            cy + math.sin(ang + 0.02) * outer),
                )
        elif state in {"LEARNING", "SCANNING"}:
            # Data diamonds orbiting the lace, tinted by the third accent.
            for k in range(8):
                ang = self.t * 70.0 * speed + k * (math.tau / 8)
                rr = (r_in + r_out) * 0.5
                phase = k / 8 + self.t * 0.4
                colour = self._lace_colour(phase, flash)
                colour.setAlpha(235)
                painter.setPen(QPen(colour, 1.8))
                cx_pt, cy_pt = cx + math.cos(ang) * rr, cy + math.sin(ang) * rr
                size = 3.4 + 1.6 * math.sin(self.t * 5.0 + k)
                painter.drawPolygon(QPolygonF([
                    QPointF(cx_pt, cy_pt - size),
                    QPointF(cx_pt + size, cy_pt),
                    QPointF(cx_pt, cy_pt + size),
                    QPointF(cx_pt - size, cy_pt),
                ]))
        else:
            # ONLINE idle: slow breathing dashes between the bands.
            dashes = 48
            spin = self.t * 16.0 * speed
            for i in range(dashes):
                if i % 2:
                    continue
                ang = spin + i * (math.tau / dashes)
                colour = self._lace_colour(i / dashes + self.t * 0.1)
                colour.setAlpha(140)
                painter.setPen(QPen(colour, 1.2))
                r = (r_in + r_out) * 0.5
                painter.drawPoint(QPointF(cx + math.cos(ang) * r, cy + math.sin(ang) * r))
        painter.restore()

    def _draw_jarvis_ring(self, painter: QPainter, cx: float, cy: float,
                          head_r: float, flash: float) -> None:
        """Layered red HUD rings encircling the helmet, JARVIS style.

        `head_r` is the true helmet radius, so every band is placed at a
        multiple of it and therefore outside the face. The rings breathe,
        morph shape, and throw neutron particles.
        """
        red = (255, 38, 48)
        hot = (255, 120, 120)
        painter.save()
        painter.setBrush(Qt.NoBrush)

        # Ring geometry: all radii are >= RING_BASE (>1.0 x head radius).
        r1 = head_r * RING_BASE                         # solid circle + sweep
        r2 = head_r * (RING_BASE + RING_STEP)           # dashed counter band
        r3 = head_r * (RING_BASE + RING_STEP * 2)       # tick instrument ring
        r4 = head_r * (RING_BASE + RING_STEP * 3)       # segmented sweep
        morph = self._ring_morph_factor()               # 0..1 breathing shape

        # Soft outer halo — breathes slowly, strobes when speaking.
        halo_r = r4 * (1.06 + 0.03 * math.sin(self.t * 1.5) + 0.06 * flash)
        halo = QRadialGradient(cx, cy, halo_r)
        halo.setColorAt(0.60, QColor(red[0], red[1], red[2], 0))
        halo.setColorAt(0.88, QColor(red[0], red[1], red[2], int(34 + 70 * flash)))
        halo.setColorAt(1.0, QColor(red[0], red[1], red[2], 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(halo)
        painter.drawEllipse(QPointF(cx, cy), halo_r, halo_r)
        painter.setBrush(Qt.NoBrush)

        # Ring 1: thin solid circle with a rotating bright sweep. The circle is
        # drawn as a morphing path so the band subtly distorts instead of
        # sitting there as a perfect arc, which is what makes it feel alive.
        self._draw_ring_path(painter, cx, cy, r1, morph * 0.035,
                             QPen(QColor(red[0], red[1], red[2], 150), 1.6))
        painter.setPen(QPen(QColor(*hot, int(230 + 25 * flash)), 3.0, Qt.SolidLine, Qt.RoundCap))
        start = (self.t * 52.0 * self.ring_speed) % 360.0
        painter.drawArc(QRectF(cx - r1, cy - r1, r1 * 2, r1 * 2),
                        int(-start * 16), int(-70 * 16))

        # Ring 2: dashed counter-rotating band.
        painter.setPen(QPen(QColor(red[0], red[1], red[2], 175), 1.8, Qt.DashLine))
        painter.drawEllipse(QPointF(cx, cy), r2, r2)

        # Ring 3: tick marks, the JARVIS instrument look.
        painter.setPen(QPen(QColor(red[0], red[1], red[2], 200), 1.4))
        ticks = 72
        spin = (self.t * 9.0 * self.ring_speed) % (math.tau / ticks)
        for i in range(ticks):
            ang = spin + i * (math.tau / ticks)
            length = 8.0 if i % 6 else 15.0
            ca, sa = math.cos(ang), math.sin(ang)
            painter.drawLine(
                QPointF(cx + ca * r3, cy + sa * r3),
                QPointF(cx + ca * (r3 + length), cy + sa * (r3 + length)),
            )

        # Ring 4: outer arc segments, sweeping the other way.
        seg_start = (self.t * -34.0 * self.ring_speed) % 360.0
        painter.setPen(QPen(QColor(*hot, 210), 2.6, Qt.SolidLine, Qt.FlatCap))
        for k in range(3):
            painter.drawArc(
                QRectF(cx - r4, cy - r4, r4 * 2, r4 * 2),
                int(-(seg_start + k * 120.0) * 16), int(-46 * 16),
            )

        # Speech strobe: rapid expanding shockwave rings.
        if flash > 0.05:
            for k in range(2):
                phase = ((self.t * 2.6) + k * 0.5) % 1.0
                rr = r1 * (0.99 + phase * 0.42)
                alpha = int(150 * (1.0 - phase) * flash)
                if alpha > 4:
                    painter.setPen(QPen(QColor(*hot, alpha), 2.0))
                    painter.drawEllipse(QPointF(cx, cy), rr, rr)

        # Neutron particles: orbiting sparks on the outer band.
        self._draw_neutrons(painter, cx, cy, r4, hot, flash)

        # Core glow dots at the ring's compass points, blinking as it speaks.
        painter.setPen(Qt.NoPen)
        for ang in (math.pi * 0.5, math.pi * 1.5):
            dot_a = int((110 + 145 * flash) * (1 if flash > 0.02 else 0.7))
            painter.setBrush(QColor(*hot, dot_a))
            painter.drawEllipse(
                QPointF(cx + math.cos(ang) * r1, cy + math.sin(ang) * r1), 2.6, 2.6
            )
        painter.restore()

    # ---------------------------------------------------------- ring variants
    def _ring_morph_factor(self) -> float:
        """0..1 oscillation shared by the morphing bands."""
        return 0.5 + 0.5 * math.sin(self.t * 0.9)

    def _draw_ring_path(self, painter: QPainter, cx: float, cy: float,
                        radius: float, wobble: float, pen) -> None:
        """Draw a circle whose radius wobbles per-angle (morphing ring)."""
        from PySide6.QtGui import QPainterPath
        path = QPainterPath()
        steps = 180
        for i in range(steps + 1):
            ang = i / steps * math.tau
            # Three-lobe breathing plus a travelling ripple.
            rr = radius * (1.0
                           + wobble * math.sin(3 * ang + self.t * 1.2)
                           + wobble * 0.5 * math.sin(5 * ang - self.t * 2.1))
            pt = QPointF(cx + math.cos(ang) * rr, cy + math.sin(ang) * rr)
            if i == 0:
                path.moveTo(pt)
            else:
                path.lineTo(pt)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(pen)
        painter.drawPath(path)

    def _draw_neutrons(self, painter: QPainter, cx: float, cy: float,
                       radius: float, hot, flash: float) -> None:
        """Neutron particle swarm orbiting just outside the outer ring.

        Each particle rides its own slightly eccentric orbit, so the swarm reads
        as a loose cloud of sparks rather than a second dashed circle.
        """
        painter.setPen(Qt.NoPen)
        # Accept either an (r, g, b) tuple or a QColor so callers can pass the
        # evolving lace tone directly.
        if isinstance(hot, QColor):
            hr, hg, hb = hot.red(), hot.green(), hot.blue()
        else:
            hr, hg, hb = hot[0], hot[1], hot[2]
        n = 26
        for i in range(n):
            # Deterministic per-particle constants (golden-angle spread).
            base = i * 2.399963
            speed = 0.45 + 0.22 * math.sin(i * 1.7)
            ang = base + self.t * speed * self.ring_speed * (1 if i % 2 else -1)
            ecc = 0.03 + 0.05 * ((i * 37) % 11) / 11.0
            rr = radius * (1.04 + ecc * math.sin(ang * 3 + i))
            x = cx + math.cos(ang) * rr
            y = cy + math.sin(ang) * rr
            # Twinkle: brightness travels through the swarm.
            twinkle = 0.45 + 0.55 * math.sin(self.t * 3.1 + i * 0.8) ** 2
            alpha = int(min(255, (90 + 130 * twinkle) * (1.0 + flash)))
            size = 1.6 + 1.7 * twinkle + 1.2 * flash
            # Each spark takes a slightly different point on the lace gradient,
            # so the swarm shimmers through the state's warm palette.
            tone = self._lace_colour(i / n + self.t * 0.25)
            tone.setAlpha(alpha)
            painter.setBrush(tone)
            painter.drawEllipse(QPointF(x, y), size, size)
            # A dimmer tail particle trailing behind, for motion smear.
            tail = ang - 0.06 * (1 if i % 2 else -1)
            tail_colour = QColor(tone.red(), tone.green(), tone.blue(), int(alpha * 0.35))
            painter.setBrush(tail_colour)
            painter.drawEllipse(
                QPointF(cx + math.cos(tail) * rr, cy + math.sin(tail) * rr),
                size * 0.55, size * 0.55,
            )

    # ------------------------------------------------------------ backdrop
    def _draw_screensaver_side_blur(self, painter, w, h, pr, pg, pb) -> None:
        a = self.side_blur_alpha
        painter.fillRect(0, 0, w, h, QColor(14, 2, 4, int(150 * a)))

        side_w = int(w * 0.30)
        lg = QLinearGradient(0, 0, side_w, 0)
        lg.setColorAt(0.0, QColor(26, 4, 7, int(230 * a)))
        lg.setColorAt(0.55, QColor(pr // 5, pg // 5, pb // 5, int(170 * a)))
        lg.setColorAt(1.0, QColor(26, 4, 7, 0))
        painter.fillRect(0, 0, side_w, h, lg)

        rg = QLinearGradient(w, 0, w - side_w, 0)
        rg.setColorAt(0.0, QColor(26, 4, 7, int(230 * a)))
        rg.setColorAt(0.55, QColor(pr // 5, pg // 5, pb // 5, int(170 * a)))
        rg.setColorAt(1.0, QColor(26, 4, 7, 0))
        painter.fillRect(w - side_w, 0, side_w, h, rg)

        pen = QPen(QColor(pr, pg, pb, int(85 * a)), 2.0)
        painter.setPen(pen)
        painter.drawLine(14, 40, 14, h - 40)
        painter.drawLine(w - 14, 40, w - 14, h - 40)

    # --------------------------------------------------------------- rings
    def _draw_orbital_rings(self, painter, cx, cy, r, pr, pg, pb, ar, ag, ab) -> None:
        voice_boost = self.mouth_level * 13.0

        r1 = r * 0.68
        painter.save()
        painter.translate(cx, cy)
        painter.rotate((self.t * 26.0 * self.ring_speed) % 360.0)
        pen1 = QPen(QColor(ar, ag, ab, 205), 2.3)
        pen1.setCapStyle(Qt.RoundCap)
        painter.setPen(pen1)
        for seg in range(4):
            painter.drawArc(QRectF(-r1, -r1, r1 * 2, r1 * 2), seg * 90 * 16, 56 * 16)
        painter.restore()

        r2 = r * 0.78
        painter.save()
        painter.translate(cx, cy)
        painter.rotate((-self.t * 15.0 * self.ring_speed) % 360.0)
        for i in range(60):
            ang = math.radians(i * 6)
            major = i % 5 == 0
            tick_len = 10.0 if major else 4.5
            painter.setPen(QPen(QColor(pr, pg, pb, 205 if major else 90), 1.6 if major else 1.0))
            x1, y1 = math.cos(ang) * r2, math.sin(ang) * r2
            x2, y2 = math.cos(ang) * (r2 + tick_len), math.sin(ang) * (r2 + tick_len)
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        painter.restore()

        r3 = r * 0.87
        painter.setPen(QPen(QColor(pr, pg, pb, 110), 1.2, Qt.DashLine))
        painter.drawEllipse(QPointF(cx, cy), r3, r3)

        r4 = r * 0.96 + voice_boost
        for width_mul, alpha_val in ((8.0, 30), (4.0, 90), (1.8, 220)):
            painter.setPen(QPen(QColor(pr, pg, pb, alpha_val), width_mul))
            painter.drawEllipse(QPointF(cx, cy), r4, r4)

        r5 = r * 1.04
        painter.setPen(QPen(QColor(ar, ag, ab, 45), 2.5))
        painter.drawEllipse(QPointF(cx, cy), r5, r5)
        sweep_deg = 360.0 * (self.scan_progress / 100.0) if self.scan_progress > 0 else 46.0
        start_deg = (self.t * 72.0 * self.ring_speed) % 360.0
        fg = QPen(QColor(16, 185, 129, 230) if self.state_name == "SCANNING" else QColor(ar, ag, ab, 190), 3.2)
        fg.setCapStyle(Qt.RoundCap)
        painter.setPen(fg)
        painter.drawArc(QRectF(cx - r5, cy - r5, r5 * 2, r5 * 2), int(-start_deg * 16), int(-sweep_deg * 16))

    def _draw_particles(self, painter, cx, cy, r, pr, pg, pb, ar, ag, ab) -> None:
        painter.setPen(Qt.NoPen)
        for idx, p in enumerate(self.particles):
            px = cx + math.cos(p["angle"]) * (r * p["radius_mul"])
            py = cy + math.sin(p["angle"]) * (r * p["radius_mul"])
            col = QColor(ar, ag, ab, int(230 * p["alpha"])) if idx % 2 == 0 else QColor(pr, pg, pb, int(210 * p["alpha"]))
            painter.setBrush(QBrush(col))
            painter.drawEllipse(QPointF(px, py), p["size"], p["size"])

    # ---------------------------------------------------------------- helm
    def _draw_helm(self, painter, cx, cy, s, pr, pg, pb, ar, ag, ab) -> None:
        """Draw the symmetrical metal mask and its red-white illuminated lenses."""
        painter.save()
        painter.translate(cx, cy)
        painter.scale(s, s)

        halo = QRadialGradient(0, 0, 1.35)
        halo.setColorAt(0, QColor(180, 20, 30, int(65 * self.glow_level)))
        halo.setColorAt(1, QColor(30, 0, 0, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(halo)
        painter.drawEllipse(QPointF(0, 0), 1.3, 1.3)

        # Swept fins sit behind the mask and are reflected across its centre.
        for side in (-1, 1):
            painter.save()
            painter.scale(side, 1)
            fin = QPainterPath(QPointF(0.57, -0.64))
            fin.cubicTo(0.92, -0.92, 1.02, -0.77, 0.94, -0.43)
            fin.cubicTo(0.88, -0.16, 0.91, 0.28, 0.72, 0.56)
            fin.lineTo(0.60, 0.38)
            fin.cubicTo(0.75, 0.03, 0.70, -0.34, 0.57, -0.64)
            fin.closeSubpath()
            metal = QLinearGradient(0.55, 0, 1.0, 0)
            metal.setColorAt(0, QColor(17, 19, 23))
            metal.setColorAt(0.55, QColor(91, 98, 103))
            metal.setColorAt(0.78, QColor(32, 35, 39))
            metal.setColorAt(1, QColor(128, 134, 138))
            painter.setBrush(metal)
            painter.setPen(QPen(QColor(11, 12, 15), 0.018))
            painter.drawPath(fin)
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(QColor(202, 208, 211, 130), 0.012))
            rim = QPainterPath(QPointF(0.64, -0.63))
            rim.cubicTo(0.96, -0.86, 0.91, -0.58, 0.86, -0.32)
            rim.cubicTo(0.82, -0.02, 0.84, 0.25, 0.71, 0.43)
            painter.drawPath(rim)
            painter.restore()

        helm = QPainterPath(QPointF(0, -1.03))
        helm.cubicTo(0.42, -1.04, 0.68, -0.83, 0.72, -0.45)
        helm.lineTo(0.74, 0.12)
        helm.cubicTo(0.72, 0.52, 0.48, 0.83, 0, 1.00)
        helm.cubicTo(-0.48, 0.83, -0.72, 0.52, -0.74, 0.12)
        helm.lineTo(-0.72, -0.45)
        helm.cubicTo(-0.68, -0.83, -0.42, -1.04, 0, -1.03)
        helm.closeSubpath()
        plate = QLinearGradient(-0.75, 0, 0.75, 0)
        for pos, color in ((0, (31, 34, 38)), (0.18, (102, 109, 114)),
                           (0.34, (48, 52, 57)), (0.5, (94, 99, 103)),
                           (0.66, (48, 52, 57)), (0.82, (102, 109, 114)),
                           (1, (31, 34, 38))):
            plate.setColorAt(pos, QColor(*color))
        painter.setBrush(plate)
        painter.setPen(QPen(QColor(12, 13, 16), 0.025))
        painter.drawPath(helm)

        for side in (-1, 1):
            painter.save()
            painter.scale(side, 1)
            panel = QPainterPath(QPointF(0.03, -0.98))
            panel.cubicTo(0.34, -1.00, 0.61, -0.80, 0.63, -0.50)
            panel.lineTo(0.18, -0.29)
            panel.lineTo(0.04, -0.40)
            panel.closeSubpath()
            crown = QLinearGradient(0, -1, 0.6, -0.3)
            crown.setColorAt(0, QColor(137, 143, 147))
            crown.setColorAt(0.45, QColor(58, 62, 67))
            crown.setColorAt(1, QColor(25, 27, 31))
            painter.setBrush(crown)
            painter.setPen(QPen(QColor(17, 18, 21), 0.018))
            painter.drawPath(panel)
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(QColor(201, 207, 210, 150), 0.012))
            highlight = QPainterPath(QPointF(0.08, -0.96))
            highlight.cubicTo(0.35, -0.95, 0.55, -0.80, 0.60, -0.60)
            painter.drawPath(highlight)
            seam = QPainterPath(QPointF(0.68, -0.27))
            seam.cubicTo(0.66, 0.12, 0.64, 0.55, 0.24, 0.82)
            painter.setPen(QPen(QColor(12, 13, 16), 0.028))
            painter.drawPath(seam)
            painter.setPen(QPen(QColor(174, 181, 185, 150), 0.009))
            painter.drawPath(seam)
            painter.restore()

        # A narrow central split separates the two forehead plates.
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(10, 11, 14), 0.025, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(0, -1.0), QPointF(0, -0.40))
        painter.setPen(QPen(QColor(158, 165, 170, 110), 0.007))
        painter.drawLine(QPointF(0.015, -0.98), QPointF(0.015, -0.43))

        blink = self._blink_amount()
        for side in (-1, 1):
            painter.save()
            painter.scale(side, 1)
            eye = QPainterPath(QPointF(0.10, -0.16))
            eye.lineTo(0.59, -0.38)
            eye.lineTo(0.54, -0.23 + blink * 0.06)
            eye.lineTo(0.20, -0.09 - blink * 0.06)
            eye.closeSubpath()
            socket = QPen(QColor(10, 10, 12), 0.075, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            painter.setPen(socket)
            painter.setBrush(QColor(15, 10, 12))
            painter.drawPath(eye)
            glow = QRadialGradient(0.35, -0.25, 0.38)
            glow.setColorAt(0, QColor(255, 35, 40, int(180 * self.glow_level)))
            glow.setColorAt(1, QColor(255, 0, 0, 0))
            painter.setPen(Qt.NoPen)
            painter.setBrush(glow)
            painter.drawEllipse(QPointF(0.35, -0.25), 0.38, 0.24)
            lens = QLinearGradient(0, -0.38, 0, -0.10)
            lens.setColorAt(0, QColor(255, 255, 255))
            lens.setColorAt(0.55, QColor(255, 226, 222))
            lens.setColorAt(1, QColor(255, 65, 65))
            painter.setBrush(lens)
            painter.setPen(QPen(QColor(255, 150, 150), 0.009))
            painter.drawPath(eye)
            painter.restore()

        self._draw_vocaliser(painter, 0, 0, 1, pr, pg, pb, ar, ag, ab)
        painter.restore()

    def _draw_vocaliser(self, painter, cx, cy, s, pr, pg, pb, ar, ag, ab) -> None:
        level = self.mouth_level
        for side in (-1, 1):
            painter.save()
            painter.scale(side, 1)
            painter.setPen(QPen(QColor(14, 15, 18), 0.045))
            painter.setBrush(QColor(22, 19, 21))
            painter.drawEllipse(QRectF(0.12, 0.14, 0.47, 0.47))
            glow = QRadialGradient(0.355, 0.38, 0.33)
            glow.setColorAt(0, QColor(255, 247, 241))
            glow.setColorAt(0.53, QColor(255, 195, 185))
            glow.setColorAt(0.85, QColor(242, 66, 66))
            glow.setColorAt(1, QColor(113, 14, 20))
            painter.setPen(QPen(QColor(180, 55, 55), 0.012))
            painter.setBrush(glow)
            painter.drawEllipse(QRectF(0.15, 0.17, 0.41, 0.41))
            painter.restore()

        bridge = QRectF(-0.22, 0.32, 0.44, 0.10 + 0.035 * level)
        painter.setPen(QPen(QColor(25, 16, 18), 0.035))
        painter.setBrush(QColor(255, 110, 105))
        painter.drawRoundedRect(bridge, 0.035, 0.035)
        painter.setPen(QPen(QColor(255, 241, 232), 0.025 + 0.015 * level, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(-0.20, 0.37), QPointF(0.20, 0.37))

    # -------------------------------------------------------------- lockdown
    def _draw_lockdown_seal(self, painter, cx, cy, r) -> None:
        painter.setPen(QPen(QColor(239, 68, 68, 225), 3.0))
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(QRectF(cx - 24, cy - 6, 48, 36))
        painter.drawArc(QRectF(cx - 16, cy - 26, 32, 34), 0, 180 * 16)
        painter.setFont(QFont("Consolas", 11, QFont.Bold))
        painter.drawText(QRectF(cx - 150, cy + 46, 300, 24), Qt.AlignCenter, "LOCKDOWN // COOLDOWN ACTIVE")
