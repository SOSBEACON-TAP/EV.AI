"""
ui/animations.py
-----------------
The animated "AI core" — EV AI's original visual identity element.
It is a custom-painted QWidget (not an image) so it can smoothly change
color and speed based on the current AIState, with no external assets.

Design notes (kept deliberately different from any franchise UI):
- Two tilted elliptical rings (one red, one blue) spin around the center
  in opposite directions, crossing each other like orbiting bands.
- A faint rotating "web" of radial lines + concentric circles sits behind
  them, and two diagonal beams sweep across the whole thing.
- A bright pulsing core sits at the center where everything crosses.
- Color/speed comes entirely from AIState.accent_hex / _speed_for_state,
  so adding a new state only requires adding a color in core/state.py.
"""

import math
from PySide6.QtCore import Qt, QTimer, Signal, QPointF, QRectF
from pathlib import Path
from PySide6.QtGui import QPainter, QColor, QPen, QPixmap, QRadialGradient, QBrush
from PySide6.QtWidgets import QWidget

from core.state import AIState
from ui import theme as _theme


# Mouths: (left, top, right, bottom) as fractions of the picture, and how far the mouth opens.
_MOUTHS = {
    "tars": (0.28, 0.72, 0.70, 0.80, 3.0),       # the blue bar becomes a thick bar
    "gideon": (0.42, 0.50, 0.58, 0.57, 1.4),
    "friday": (0.36, 0.62, 0.64, 0.74, 1.0),
    "ultron": (0.30, 0.66, 0.70, 0.80, 0.5),
}
# Baymax has no mouth: the line between his eyes thickens as he speaks. (x0, y0, x1, y1) of the line.
_MOUTH_LINE = {"baymax": (0.345, 0.504, 0.685, 0.587)}
# Blinking: the eyes squash shut for a moment. shape, cover colour, line colour, then the eye boxes (l, t, r, b).
_EYES = {
    "baymax": ("ellipse", (244, 245, 247), (10, 10, 12), [(0.225, 0.37, 0.36, 0.60), (0.655, 0.45, 0.80, 0.68)]),
    "tars": ("rect", (4, 10, 20), (70, 190, 255), [(0.14, 0.36, 0.34, 0.52), (0.59, 0.36, 0.80, 0.52)]),
}
_FLICKER = {"gideon", "jarvis", "game", "friday", "karen"}      # holograms: a faint electrical shimmer


def _face_path(key: str):
    here = Path(__file__).resolve().parent.parent
    for base in (here, here / "_internal"):
        f = base / "assets" / "modes" / f"{key}.png"
        if f.exists():
            return f
    return None


class AICoreWidget(QWidget):
    """Custom-painted animated indicator representing EV's current state."""

    state_changed = Signal(AIState)
    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(160, 160)
        self._state = AIState.IDLE
        self._angle = 0.0          # base rotation angle, degrees
        self._pulse_phase = 0.0    # 0..1 pulse cycle position
        self._jarvis = False       # all-yellow look when Jarvis is switched on
        self._ultron = False       # all-red look when Ultron is switched on
        self._tint = None          # (ring1, ring2) hex colours for Game / Karen mode
        self._face = None          # the picture of the current mode (Tars, Gideon, glasses...)
        self._face_key = None
        self._ring_t = 0.0         # clock of the EV logo rings (runs faster while EV is busy)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(30)  # ~33 FPS, light on CPU

    # -- public API -----------------------------------------------------
    def set_state(self, state: AIState) -> None:
        if state != self._state:
            self._state = state
            self.state_changed.emit(state)
            self.update()

    def state(self) -> AIState:
        return self._state

    def palette_colors(self):
        """(centre accent, ring colour 1, ring colour 2) — all gold in Jarvis mode."""
        accent = QColor(self._state.accent_hex)
        red, blue = _theme.core_colors()
        if self._jarvis:
            red, blue = QColor("#FFC400"), QColor("#FFE066")
            if self._state != AIState.ERROR:
                accent = QColor("#FFC400")
        if self._ultron:
            red, blue = QColor("#FF2A2A"), QColor("#C81010")
            if self._state != AIState.ERROR:
                accent = QColor("#FF2A2A")
        if self._tint:
            red, blue = QColor(self._tint[0]), QColor(self._tint[1])
            if self._state != AIState.ERROR:
                accent = QColor(self._tint[0])
        return accent, red, blue

    def set_face(self, key) -> None:
        """Show the face picture of a mode in the middle of the core (None = the plain EV core)."""
        if key == self._face_key:
            return
        self._face_key = key
        self._face = None
        if key:
            f = _face_path(key)
            if f is not None:
                pm = QPixmap(str(f))
                self._face = pm if not pm.isNull() else None
        self.setCursor(Qt.PointingHandCursor if key == "edith" else Qt.ArrowCursor)
        self.update()

    def face_key(self):
        return self._face_key

    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def _face_clock(self):
        """Smooth animation state (seconds, mouth openness 0..1, blink 0..1), advanced once per frame."""
        import time as _t
        now = _t.monotonic()
        dt = min(0.1, max(0.001, now - getattr(self, "_fc_last", now)))
        self._fc_last = now
        speaking = self._state == AIState.SPEAKING
        # speech rhythm: a new "syllable" about 8 times a second, with a short pause every few words
        k = int(now * 8)
        h = (k * 2654435761) & 0xFFFFFFFF
        target = 0.25 + 0.75 * ((h >> 8) % 100) / 100.0
        if (k // 9) % 3 == 2 and (k % 9) > 5:
            target = 0.0
        if not speaking:
            target = 0.0
        v = getattr(self, "_mouth_v", 0.0)
        v += (target - v) * (1 - math.exp(-dt * (34 if target > v else 16)))      # opens fast, closes a little slower
        self._mouth_v = v
        # blinking every 2.5 to 6 seconds
        nb = getattr(self, "_next_blink", now + 3.0)
        blink = 0.0
        if now >= nb:
            span = now - nb
            blink = 1 - abs(span / 0.09 - 1) if span < 0.18 else 0.0
            if span >= 0.18:
                self._next_blink = now + 2.5 + (((int(now * 1000) * 40503) & 0xFFFF) / 65535.0) * 3.5
        else:
            self._next_blink = nb
        return now, v, max(0.0, blink)

    def _draw_face(self, painter, cx, cy, radius, accent) -> None:
        """The mode's picture on its own, alive: it floats, sways and breathes, glows in the mode colour and has a scan
        line sliding over it. Eyes blink; a speaking mouth moves with a speech rhythm and the head nods a little.
        Listening sends out ripples, thinking sends sparks around it, speaking makes it pulse."""
        pm = self._face
        now, mouth_v, blink = self._face_clock()
        ph = self._pulse_phase * 2 * math.pi
        st = self._state
        key = self._face_key
        box = radius * 1.7
        scale = min(box / pm.width(), box / pm.height())
        if pm.width() > pm.height() * 1.8:                      # wide pictures (glasses, Jarvis) use the full width
            scale = (radius * 2.0) / pm.width()
        speaking = st == AIState.SPEAKING
        breathe = 1.0 + 0.02 * math.sin(ph) + (0.025 * mouth_v if speaking else 0.0)
        tw, th = pm.width() * scale * breathe, pm.height() * scale * breathe
        cy = cy + math.sin(ph) * radius * 0.03                   # a slow float
        cx = cx + math.sin(now * 0.7) * radius * 0.012
        big = max(tw, th)

        col = QColor("#FF5252") if st == AIState.ERROR else QColor(accent)
        beat = 0.5 + 0.5 * math.sin(ph * (3 if speaking else 1))
        room = min(self.width(), self.height()) / 2 - 2           # a glow must fade out before the edge of this widget
        for rad, a0 in ((0.85, 34), (0.6, 70)):                  # two soft layers of glow
            gr = min(big * rad, room)
            glow = QRadialGradient(cx, cy, gr)
            col.setAlpha(int(a0 * (0.6 + 0.7 * beat)))
            glow.setColorAt(0.0, col)
            col.setAlpha(int(a0 * (0.6 + 0.7 * beat) * 0.35))
            glow.setColorAt(0.55, col)
            col.setAlpha(0)
            glow.setColorAt(1.0, col)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(glow))
            painter.drawEllipse(QPointF(cx, cy), gr, gr)

        if st == AIState.LISTENING:                              # ripples spreading outwards
            for k in range(3):
                t = (self._pulse_phase * 2 + k / 3) % 1.0
                c = QColor(accent)
                c.setAlpha(int(150 * (1 - t) ** 1.5))
                painter.setPen(QPen(c, 2))
                painter.setBrush(Qt.NoBrush)
                painter.drawEllipse(QPointF(cx, cy), big * (0.45 + 0.5 * t), big * (0.45 + 0.5 * t))
        elif st in (AIState.THINKING, AIState.PROCESSING, AIState.EXECUTING):   # sparks circling, with fading trails
            painter.setPen(Qt.NoPen)
            for k in range(6):
                for tr in range(5):
                    a = math.radians(self._angle * 3 + k * 60 - tr * 7)
                    c = QColor(accent)
                    c.setAlpha(int((230 if k == 0 else 150) * (1 - tr / 5)))
                    painter.setBrush(c)
                    rr = 4 - tr * 0.55
                    painter.drawEllipse(QPointF(cx + math.cos(a) * big * 0.62, cy + math.sin(a) * big * 0.62), rr, rr)

        w, h = int(tw), int(th)
        if w < 8 or h < 8:
            return
        layer = QPixmap(w, h)
        layer.fill(Qt.transparent)
        lp = QPainter(layer)
        lp.setRenderHint(QPainter.Antialiasing)
        lp.setRenderHint(QPainter.SmoothPixmapTransform)
        lp.drawPixmap(0, 0, w, h, pm)

        mouth = _MOUTHS.get(key)
        if mouth and mouth_v > 0.02:                             # the mouth opens and closes with the speech
            x0, y0, x1, y1, gain = mouth
            sx0, sy0, sx1, sy1 = int(x0 * pm.width()), int(y0 * pm.height()), int(x1 * pm.width()), int(y1 * pm.height())
            dw, dh = (x1 - x0) * w, (y1 - y0) * h
            grow = 1.0 + gain * mouth_v
            cxm, cym = (x0 + x1) / 2 * w, (y0 + y1) / 2 * h
            lp.drawPixmap(QRectF(cxm - dw / 2, cym - dh * grow / 2, dw, dh * grow), pm,
                          QRectF(sx0, sy0, sx1 - sx0, sy1 - sy0))
        line = _MOUTH_LINE.get(key)
        if line:                                                 # Baymax: the line between his eyes thickens as he talks
            lp.setPen(QPen(QColor(10, 10, 12), max(1.0, w * (0.006 + 0.03 * mouth_v)), Qt.SolidLine, Qt.RoundCap))
            lp.drawLine(QPointF(line[0] * w, line[1] * h), QPointF(line[2] * w, line[3] * h))
        eyes = _EYES.get(key)
        if eyes and blink > 0.02:                                # eyes squash shut and open again
            shape, cover, ink, boxes = eyes
            for l, t, r, b in boxes:
                rect = QRectF(l * w, t * h, (r - l) * w, (b - t) * h)
                lp.setPen(Qt.NoPen)
                lp.setBrush(QColor(*cover))
                (lp.drawEllipse if shape == "ellipse" else lp.drawRect)(rect)
                shut = rect.height() * max(0.08, 1 - blink)
                lid = QRectF(rect.left(), rect.center().y() - shut / 2, rect.width(), shut)
                lp.setBrush(QColor(*ink))
                (lp.drawEllipse if shape == "ellipse" else lp.drawRect)(lid)

        lp.setCompositionMode(QPainter.CompositionMode_SourceAtop)
        y = int(((self._angle / 360.0 * 1.6) % 1.0) * (h + 40)) - 20      # a faint scan line
        lp.fillRect(0, y, w, 2, QColor(255, 255, 255, 38))
        lp.fillRect(0, y + 2, w, 10, QColor(accent.red(), accent.green(), accent.blue(), 16))
        # soften the edges so the picture melts into the screen instead of showing its rectangle
        lp.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        lp.translate(w / 2.0, h / 2.0)
        lp.scale(w / 2.0, h / 2.0)
        fade = QRadialGradient(0.0, 0.0, 1.0)
        fade.setColorAt(0.0, QColor(0, 0, 0, 255))
        fade.setColorAt(0.78, QColor(0, 0, 0, 255))
        fade.setColorAt(1.0, QColor(0, 0, 0, 0))
        lp.fillRect(QRectF(-1.0, -1.0, 2.0, 2.0), QBrush(fade))
        lp.end()

        # a hologram shimmers; every few seconds it glitches for a blink: a band slips sideways
        opacity = 1.0
        if key in _FLICKER:
            opacity = 0.9 + 0.1 * math.sin(now * 37) * math.sin(now * 11)
        painter.setOpacity(opacity)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.save()
        painter.translate(cx, cy)
        tilt = math.sin(now * 0.9) * 1.1 + (math.sin(now * 5.5) * 1.6 * mouth_v if speaking else 0.0)
        painter.rotate(tilt)                                     # a gentle sway, and a nod while speaking
        gl = key in _FLICKER and int(now * 3) % 9 == 0 and (now * 3) % 1 < 0.12
        if gl:
            band_y = int(((now * 7) % 1.0) * h * 0.8)
            band_h = max(6, h // 12)
            painter.drawPixmap(int(-w / 2), int(-h / 2), layer, 0, 0, w, band_y)
            painter.drawPixmap(int(-w / 2 + w * 0.03), int(-h / 2 + band_y), layer, 0, band_y, w, band_h)
            painter.drawPixmap(int(-w / 2), int(-h / 2 + band_y + band_h), layer, 0, band_y + band_h, w, h - band_y - band_h)
        else:
            painter.drawPixmap(int(-w / 2), int(-h / 2), layer)
        painter.restore()
        painter.setOpacity(1.0)

    def set_tint(self, colours) -> None:
        self._tint = colours
        self.update()

    def set_ultron(self, on: bool) -> None:
        if on != self._ultron:
            self._ultron = on
            self.update()

    def set_jarvis(self, on: bool) -> None:
        """Jarvis look: the whole core turns gold instead of red + blue."""
        if on != self._jarvis:
            self._jarvis = on
            self.update()

    # -- animation --------------------------------------------------------
    def _speed_for_state(self) -> float:
        """Degrees advanced per tick — busier states spin/pulse faster."""
        return {
            AIState.IDLE: 0.4,
            AIState.LISTENING: 1.6,
            AIState.THINKING: 2.2,
            AIState.PROCESSING: 2.6,
            AIState.EXECUTING: 3.2,
            AIState.SPEAKING: 2.0,
            AIState.ERROR: 0.2,
        }.get(self._state, 0.5)

    def set_boost(self, factor: float) -> None:
        """Overdrive turns the core faster (1.0 = normal)."""
        self._boost = max(0.1, float(factor))

    def _tick(self) -> None:
        self._angle = (self._angle + self._speed_for_state() * getattr(self, "_boost", 1.0)) % 360
        self._pulse_phase = (self._pulse_phase + 0.02) % 1.0
        self._ring_t += 0.03 * (self._speed_for_state() / 0.4) * getattr(self, "_boost", 1.0)
        self.update()

    # -- painting ---------------------------------------------------------
    def paintEvent(self, event):  # noqa: N802 (Qt naming convention)
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.Antialiasing)

            w, h = self.width(), self.height()
            size = min(w, h) - 20
            cx, cy = w / 2, h / 2
            radius = size / 2

            accent, red, blue = self.palette_colors()

            if self._face_key == "ev" and not self._ultron and not self._jarvis:
                self._draw_ev_avatar(painter, cx, cy, radius, accent, red, blue)
            elif self._face_key == "jarvis" and not self._ultron:
                self._draw_jarvis_reactor(painter, cx, cy, radius, QColor("#FFC400") if self._state != AIState.ERROR else accent)
            elif self._face_key == "overdrive" and not self._ultron:
                self._draw_overdrive_reactor(painter, cx, cy, radius, accent)
            elif self._face is not None:
                self._draw_face(painter, cx, cy, radius, accent)
            elif self._jarvis:
                self._draw_jarvis_reactor(painter, cx, cy, radius, accent)
            else:
                self._draw_reactor(painter, cx, cy, radius, accent, red, blue)
        finally:
            # Guarantees the painter is always closed, even if something
            # above raises (e.g. the process gets interrupted mid-frame) —
            # an unclosed painter is what causes Qt's endless
            # "QBackingStore::endPaint() called with active painter"
            # warning spam.
            painter.end()

    def _draw_reactor(self, painter, cx, cy, radius, accent, red, blue):
        """The centre of every mode: an arc reactor. A steel bezel with notches, a turning segmented outer ring,
        ten copper coil blocks, counter-turning dashed rings, an orbiting spark, a scanning sweep, a pulsing ripple,
        and a bright core with a turning triangle and hexagon. Colour follows the current mode and state; the
        rings keep turning at idle and speed up while EV is busy."""
        from PySide6.QtGui import QBrush, QConicalGradient, QPainterPath, QRadialGradient
        pulse = 0.5 + 0.5 * math.sin(self._pulse_phase * 2 * math.pi)
        spin = self._ring_t * 20.0                              # degrees: visibly turning even when idle
        glow = QColor(accent)
        gr, gg, gb = glow.red(), glow.green(), glow.blue()
        bl = (blue.red(), blue.green(), blue.blue())
        painter.save()
        painter.translate(cx, cy)
        painter.scale(radius / 120.0, radius / 120.0)          # everything below is drawn for a 120 radius
        # breathing halo
        halo = QRadialGradient(QPointF(0, 0), 150)
        halo.setColorAt(0.70, QColor(gr, gg, gb, int(40 + 40 * pulse)))
        halo.setColorAt(1.0, QColor(gr, gg, gb, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(halo))
        painter.drawEllipse(QPointF(0, 0), 150, 150)
        # ripple: a ring that grows out of the core and fades
        rp = (self._pulse_phase * 1.0) % 1.0
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(gr, gg, gb, int(120 * (1 - rp))), 2))
        painter.drawEllipse(QPointF(0, 0), 40 + 76 * rp, 40 + 76 * rp)
        # steel bezel with a bright rim and dark inside
        bez = QRadialGradient(QPointF(-30, -34), 170)
        bez.setColorAt(0.0, QColor(118, 130, 148))
        bez.setColorAt(0.6, QColor(52, 62, 78))
        bez.setColorAt(1.0, QColor(24, 30, 42))
        painter.setPen(QPen(QColor(190, 202, 218), 2.4))
        painter.setBrush(QBrush(bez))
        painter.drawEllipse(QPointF(0, 0), 117, 117)
        painter.setPen(QPen(QColor(6, 10, 18), 1.5))
        painter.setBrush(QColor(5, 10, 18))
        painter.drawEllipse(QPointF(0, 0), 106, 106)
        # twelve bolts on the bezel
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(170, 182, 198))
        for n in range(12):
            a = math.radians(n * 30 + 15)
            painter.drawEllipse(QPointF(111.5 * math.cos(a), 111.5 * math.sin(a)), 2.1, 2.1)
        # outer segmented ring, turning clockwise (thick lit dashes)
        painter.setBrush(Qt.NoBrush)
        pen = QPen(QColor(gr, gg, gb, 235), 4.2)
        pen.setCapStyle(Qt.FlatCap)
        painter.setPen(pen)
        for n in range(12):
            a0 = n * 30 + spin * 0.8
            painter.drawArc(QRectF(-102, -102, 204, 204), int(-a0 * 16), int(-19 * 16))
        # fine tick scale, turning the other way
        painter.setPen(QPen(QColor(gr, gg, gb, 150), 1.1))
        for n in range(90):
            a = math.radians(n * 4 - spin * 0.5)
            r1, r2 = 92, (97 if n % 5 else 99)
            painter.drawLine(QPointF(r1 * math.cos(a), r1 * math.sin(a)), QPointF(r2 * math.cos(a), r2 * math.sin(a)))
        # ten coil blocks with copper windings, turning
        rect_o, rect_i = QRectF(-88, -88, 176, 176), QRectF(-60, -60, 120, 120)
        for n in range(10):
            a0 = n * 36 + spin * 0.35
            path = QPainterPath()
            path.arcMoveTo(rect_o, -a0)
            path.arcTo(rect_o, -a0, -27)
            path.arcTo(rect_i, -a0 - 27, 27)
            path.closeSubpath()
            g = QRadialGradient(QPointF(0, 0), 88)
            g.setColorAt(0.64, QColor(30, 44, 62))
            g.setColorAt(1.0, QColor(70, 90, 116))
            painter.setPen(QPen(QColor(gr, gg, gb, 210), 1.3))
            painter.setBrush(QBrush(g))
            painter.drawPath(path)
            painter.setPen(QPen(QColor(226, 140, 58, 225), 0.9))
            for k in range(1, 6):
                r = 60 + k * 4.6
                painter.drawArc(QRectF(-r, -r, 2 * r, 2 * r), int((-a0 - 3) * 16), int(-21 * 16))
        # counter-turning ring in the second colour (dashes)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(*bl, 220), 2.6))
        for n in range(8):
            a0 = n * 45 - spin * 1.3
            painter.drawArc(QRectF(-72, -72, 144, 144), int(-a0 * 16), int(-24 * 16))
        # thin fast inner ring with a gap
        painter.setPen(QPen(QColor(255, 255, 255, 170), 1.4))
        painter.drawArc(QRectF(-54, -54, 108, 108), int((spin * 2.2) * 16), int(250 * 16))
        # scanning sweep: a fading wedge that turns round the coil area
        sweep = QConicalGradient(QPointF(0, 0), -spin * 1.6)
        sweep.setColorAt(0.0, QColor(gr, gg, gb, 110))
        sweep.setColorAt(0.18, QColor(gr, gg, gb, 0))
        sweep.setColorAt(1.0, QColor(gr, gg, gb, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(sweep))
        painter.drawEllipse(QPointF(0, 0), 88, 88)
        # a spark orbiting on the outer ring, with a short tail
        for t in range(8):
            a = math.radians(spin * 2.6 - t * 11)
            painter.setBrush(QColor(255, 255, 255, 230 - t * 28))
            rr = 3.4 - t * 0.3
            painter.drawEllipse(QPointF(102 * math.cos(a), 102 * math.sin(a)), rr, rr)
        # glowing ring and core
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(gr, gg, gb, 240), 2.6))
        painter.drawEllipse(QPointF(0, 0), 50, 50)
        cg = QRadialGradient(QPointF(0, 0), 52)
        cg.setColorAt(0.0, QColor(255, 255, 255, 255))
        cg.setColorAt(0.3, QColor(gr, gg, gb, int(220 + 35 * pulse)))
        cg.setColorAt(1.0, QColor(gr, gg, gb, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(cg))
        painter.drawEllipse(QPointF(0, 0), 52, 52)
        # hexagon and triangle in the core, turning opposite ways
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(255, 255, 255, 150), 1.1))
        hexp = QPainterPath()
        for n in range(6):
            a = math.radians(n * 60 + spin * 0.7)
            pt = QPointF(40 * math.cos(a), 40 * math.sin(a))
            hexp.moveTo(pt) if n == 0 else hexp.lineTo(pt)
        hexp.closeSubpath()
        painter.drawPath(hexp)
        painter.setPen(QPen(QColor(255, 255, 255, 230), 1.6))
        tri = QPainterPath()
        for n in range(3):
            a = math.radians(-90 + n * 120 - spin * 0.9)
            pt = QPointF(27 * math.cos(a), 27 * math.sin(a))
            tri.moveTo(pt) if n == 0 else tri.lineTo(pt)
        tri.closeSubpath()
        painter.drawPath(tri)
        # glass highlight over the top-left of the whole reactor
        hl = QRadialGradient(QPointF(-42, -52), 80)
        hl.setColorAt(0.0, QColor(255, 255, 255, 46))
        hl.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(hl))
        painter.drawEllipse(QPointF(0, 0), 106, 106)
        painter.restore()

    def _draw_jarvis_reactor(self, painter, cx, cy, radius, accent):
        """Jarvis's own arc reactor, all gold, steel and white. Dark glass disc, a lit outer ring made of turning dashes, a
        measured tick scale, twelve steel coil blocks that slowly turn, a counter-turning ring, a golden sweep, an orbiting
        spark, a pulsing ripple, and a bright core with a hexagon and a hollow triangle turning opposite ways."""
        from PySide6.QtGui import QBrush, QConicalGradient, QPainterPath, QRadialGradient
        pulse = 0.5 + 0.5 * math.sin(self._pulse_phase * 2 * math.pi)
        spin = self._ring_t * 20.0                              # turns visibly at idle, faster while EV is busy
        gold = QColor(accent)
        gr, gg, gb = gold.red(), gold.green(), gold.blue()
        painter.save()
        painter.translate(cx, cy)
        painter.scale(radius / 120.0, radius / 120.0)
        # soft halo
        halo = QRadialGradient(QPointF(0, 0), 150)
        halo.setColorAt(0.70, QColor(gr, gg, gb, int(46 + 40 * pulse)))
        halo.setColorAt(1.0, QColor(gr, gg, gb, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(halo))
        painter.drawEllipse(QPointF(0, 0), 150, 150)
        # ripple growing out of the core
        rp = self._pulse_phase % 1.0
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(gr, gg, gb, int(120 * (1 - rp))), 2))
        painter.drawEllipse(QPointF(0, 0), 40 + 76 * rp, 40 + 76 * rp)
        # dark glass disc with a gold rim
        disc = QRadialGradient(QPointF(0, -20), 130)
        disc.setColorAt(0.0, QColor(26, 32, 44))
        disc.setColorAt(1.0, QColor(4, 7, 12))
        painter.setBrush(QBrush(disc))
        painter.setPen(QPen(QColor(gr, gg, gb, 235), 2.6))
        painter.drawEllipse(QPointF(0, 0), 117, 117)
        # outer ring of lit dashes, turning
        pen = QPen(QColor(gr, gg, gb, 235), 4.0)
        pen.setCapStyle(Qt.FlatCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        for n in range(12):
            a0 = n * 30 + spin * 0.8
            painter.drawArc(QRectF(-104, -104, 208, 208), int(-a0 * 16), int(-20 * 16))
        # measured ticks, turning the other way
        for n in range(72):
            a = math.radians(n * 5 - spin * 0.4)
            major = n % 3 == 0
            r1, r2 = (90 if major else 94), 98
            painter.setPen(QPen(QColor(gr, gg, gb, 230 if major else 110), 1.5 if major else 0.9))
            painter.drawLine(QPointF(r1 * math.cos(a), r1 * math.sin(a)), QPointF(r2 * math.cos(a), r2 * math.sin(a)))
        # twelve steel coil blocks with a glowing slit, turning slowly
        outer, inner, span = QRectF(-84, -84, 168, 168), QRectF(-56, -56, 112, 112), 24.0
        for n in range(12):
            a0 = n * 30 - 15 + 3 + spin * 0.3
            path = QPainterPath()
            path.arcMoveTo(outer, -a0)
            path.arcTo(outer, -a0, -span)
            path.arcTo(inner, -a0 - span, span)
            path.closeSubpath()
            g = QRadialGradient(QPointF(0, 0), 84)
            g.setColorAt(0.62, QColor(40, 50, 64))
            g.setColorAt(0.82, QColor(96, 108, 126))
            g.setColorAt(1.0, QColor(60, 70, 88))
            painter.setBrush(QBrush(g))
            painter.setPen(QPen(QColor(gr, gg, gb, 170), 0.9))
            painter.drawPath(path)
            m = math.radians(a0 + span / 2)
            painter.setPen(QPen(QColor(gr, gg, gb, int(180 + 70 * pulse)), 1.8, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(QPointF(66 * math.cos(m), 66 * math.sin(m)), QPointF(76 * math.cos(m), 76 * math.sin(m)))
        # counter-turning gold dashes and a thin fast white arc
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(255, 226, 120, 215), 2.4))
        for n in range(8):
            a0 = n * 45 - spin * 1.3
            painter.drawArc(QRectF(-70, -70, 140, 140), int(-a0 * 16), int(-22 * 16))
        painter.setPen(QPen(QColor(255, 255, 255, 170), 1.3))
        painter.drawArc(QRectF(-52, -52, 104, 104), int(spin * 2.2 * 16), int(240 * 16))
        # golden sweep over the coils
        sweep = QConicalGradient(QPointF(0, 0), -spin * 1.6)
        sweep.setColorAt(0.0, QColor(gr, gg, gb, 105))
        sweep.setColorAt(0.18, QColor(gr, gg, gb, 0))
        sweep.setColorAt(1.0, QColor(gr, gg, gb, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(sweep))
        painter.drawEllipse(QPointF(0, 0), 84, 84)
        # orbiting spark with a tail
        for t in range(8):
            a = math.radians(spin * 2.6 - t * 11)
            painter.setBrush(QColor(255, 250, 220, 235 - t * 28))
            rr = 3.4 - t * 0.3
            painter.drawEllipse(QPointF(104 * math.cos(a), 104 * math.sin(a)), rr, rr)
        # core
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(gr, gg, gb, 240), 2.4))
        painter.drawEllipse(QPointF(0, 0), 48, 48)
        core = QRadialGradient(QPointF(0, 0), 48)
        core.setColorAt(0.0, QColor(255, 255, 255, 255))
        core.setColorAt(0.30, QColor(255, 244, 200, 255))
        core.setColorAt(0.62, QColor(gr, gg, gb, int(205 + 50 * pulse)))
        core.setColorAt(1.0, QColor(gr, gg, gb, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(core))
        painter.drawEllipse(QPointF(0, 0), 48, 48)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(255, 255, 255, 140), 1.1))
        hexp = QPainterPath()
        for n in range(6):
            a = math.radians(n * 60 + spin * 0.7)
            pt = QPointF(38 * math.cos(a), 38 * math.sin(a))
            hexp.moveTo(pt) if n == 0 else hexp.lineTo(pt)
        hexp.closeSubpath()
        painter.drawPath(hexp)
        painter.setPen(QPen(QColor(255, 255, 255, 230), 1.6))
        tri = QPainterPath()
        for n in range(3):
            a = math.radians(-90 + n * 120 - spin * 0.9)
            pt = QPointF(26 * math.cos(a), 26 * math.sin(a))
            tri.moveTo(pt) if n == 0 else tri.lineTo(pt)
        tri.closeSubpath()
        painter.drawPath(tri)
        # glass highlight
        hl = QRadialGradient(QPointF(-42, -52), 80)
        hl.setColorAt(0.0, QColor(255, 255, 255, 40))
        hl.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(hl))
        painter.drawEllipse(QPointF(0, 0), 108, 108)
        painter.restore()

    def _draw_overdrive_reactor(self, painter, cx, cy, radius, accent):
        """Overdrive's own look, nothing like Jarvis's calm gold reactor: a hot turbine. Fast spinning fan blades, a
        flickering ring of flames, shock rings that burst outwards, and a white-hot core that throbs. Orange and red."""
        from PySide6.QtGui import QBrush, QPainterPath, QRadialGradient
        t = self._ring_t
        pulse = 0.5 + 0.5 * math.sin(self._pulse_phase * 2 * math.pi * 2)       # throbs twice as fast as the others
        spin = t * 55.0
        hot = QColor("#FF3B00") if self._state != AIState.ERROR else QColor(accent)
        mid = QColor("#FF8A00")
        painter.save()
        painter.translate(cx, cy)
        painter.scale(radius / 120.0, radius / 120.0)
        halo = QRadialGradient(QPointF(0, 0), 155)
        halo.setColorAt(0.55, QColor(255, 80, 0, int(60 + 60 * pulse)))
        halo.setColorAt(1.0, QColor(255, 80, 0, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(halo))
        painter.drawEllipse(QPointF(0, 0), 155, 155)
        # shock rings bursting outwards
        for k in range(2):
            rp = (self._pulse_phase * 2 + k * 0.5) % 1.0
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(QColor(255, 140, 0, int(170 * (1 - rp))), 3.0 * (1 - rp) + 0.5))
            painter.drawEllipse(QPointF(0, 0), 50 + 70 * rp, 50 + 70 * rp)
        # dark disc
        disc = QRadialGradient(QPointF(0, 0), 112)
        disc.setColorAt(0.0, QColor(40, 10, 4))
        disc.setColorAt(1.0, QColor(10, 3, 2))
        painter.setBrush(QBrush(disc))
        painter.setPen(QPen(hot, 3))
        painter.drawEllipse(QPointF(0, 0), 108, 108)
        # flames: a ring of flickering teeth
        painter.setPen(Qt.NoPen)
        teeth = 28
        for n in range(teeth):
            a = math.radians(n * 360 / teeth - spin * 0.25)
            flick = 0.55 + 0.45 * math.sin(t * 9 + n * 1.7)
            r0, r1 = 92, 92 + 14 * flick
            w = math.radians(360 / teeth * 0.42)
            path = QPainterPath()
            path.moveTo(r0 * math.cos(a - w), r0 * math.sin(a - w))
            path.lineTo(r1 * math.cos(a), r1 * math.sin(a))
            path.lineTo(r0 * math.cos(a + w), r0 * math.sin(a + w))
            path.closeSubpath()
            painter.setBrush(QBrush(QColor(255, int(90 + 110 * flick), 0, 215)))
            painter.drawPath(path)
        # turbine: six curved blades, spinning fast
        for n in range(6):
            a = math.radians(n * 60 + spin)
            painter.save()
            painter.rotate(math.degrees(a))
            blade = QPainterPath()
            blade.moveTo(14, 0)
            blade.cubicTo(40, -26, 70, -30, 84, -8)
            blade.cubicTo(66, -12, 42, -8, 14, 8)
            blade.closeSubpath()
            g = QRadialGradient(QPointF(14, 0), 80)
            g.setColorAt(0.0, QColor(255, 235, 190, 235))
            g.setColorAt(0.5, mid)
            g.setColorAt(1.0, hot)
            painter.setBrush(QBrush(g))
            painter.setPen(QPen(QColor(255, 200, 120, 160), 1))
            painter.drawPath(blade)
            painter.restore()
        # blurred ghost blades make the speed visible
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(255, 120, 0, 70), 5))
        painter.drawArc(QRectF(-74, -74, 148, 148), int(-spin * 16 * 3) % (360 * 16), 70 * 16)
        painter.drawArc(QRectF(-74, -74, 148, 148), int(-spin * 16 * 3 + 180 * 16) % (360 * 16), 70 * 16)
        # white-hot core
        core = QRadialGradient(QPointF(0, 0), 26 + 5 * pulse)
        core.setColorAt(0.0, QColor(255, 255, 255, 255))
        core.setColorAt(0.45, QColor(255, 220, 120, 245))
        core.setColorAt(1.0, QColor(255, 80, 0, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(core))
        painter.drawEllipse(QPointF(0, 0), 28 + 5 * pulse, 28 + 5 * pulse)
        painter.restore()

    def _draw_web(self, painter, cx, cy, radius, accent):
        """Faint rotating web: a few concentric circles crossed by radial
        spokes, like a spiderweb — sits behind everything else."""
        web_color = QColor(accent)
        web_color.setAlpha(45)
        pen = QPen(web_color, 1)
        painter.setPen(pen)

        # Concentric circles
        for frac in (0.35, 0.6, 0.85, 1.05):
            r = radius * frac
            painter.drawEllipse(QPointF(cx, cy), r, r)

        # Radial spokes, slowly counter-rotating
        spoke_angle = -self._angle * 0.3
        spoke_count = 8
        for i in range(spoke_count):
            a = math.radians(spoke_angle + i * (360 / spoke_count))
            x2 = cx + radius * 1.05 * math.cos(a)
            y2 = cy + radius * 1.05 * math.sin(a)
            painter.drawLine(QPointF(cx, cy), QPointF(x2, y2))

    def _draw_beams(self, painter, cx, cy, radius, red, blue):
        """Two long diagonal beams crossing through the center, like laser
        lines, rotating slowly in opposite directions."""
        beam_len = radius * 1.35

        def draw_beam(angle_deg, color, width):
            a = math.radians(angle_deg)
            dx, dy = math.cos(a) * beam_len, math.sin(a) * beam_len
            c = QColor(color)
            c.setAlpha(190)
            pen = QPen(c, width)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.drawLine(QPointF(cx - dx, cy - dy), QPointF(cx + dx, cy + dy))

        draw_beam(self._angle * 1.1 + 20, red, 2)
        draw_beam(-self._angle * 0.9 - 20, blue, 2)

    def _draw_orbit_rings(self, painter, cx, cy, radius, red, blue):
        """Several tilted elliptical rings spinning at different speeds/
        sizes, crossing each other like orbiting bands around an atom."""

        def draw_ring(angle_deg, tilt_deg, color, squash, size_frac, width, alpha):
            painter.save()
            painter.translate(cx, cy)
            painter.rotate(angle_deg)
            c = QColor(color)
            c.setAlpha(alpha)
            pen = QPen(c, width)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.scale(1.0, squash)
            painter.rotate(tilt_deg)
            painter.drawEllipse(QPointF(0, 0), radius * size_frac, radius * size_frac)
            painter.restore()

        # Main large rings (bold, opposite spin)
        draw_ring(self._angle, 15, red, 0.45, 0.92, 5, 210)
        draw_ring(-self._angle * 1.15, -15, blue, 0.45, 0.92, 5, 210)

        # Extra mid-size rings, different tilt/speed, slightly fainter
        draw_ring(-self._angle * 0.7 + 60, 55, red, 0.65, 0.72, 3, 150)
        draw_ring(self._angle * 0.85 - 60, -55, blue, 0.65, 0.72, 3, 150)

        # Small fast inner rings for extra depth
        draw_ring(self._angle * 1.6, 35, red, 0.3, 0.42, 2, 170)
        draw_ring(-self._angle * 1.8, -35, blue, 0.3, 0.42, 2, 170)

    # colour (0 = first ring colour, 1 = second), half-width, half-height (fractions of the radius), tilt, turns per second
    _EV_RINGS = ((0, 0.88, 0.30, 0, 0.11), (1, 0.88, 0.30, 60, -0.077), (0, 0.75, 0.22, 120, 0.059),
                 (1, 0.75, 0.22, 30, -0.09), (0, 0.60, 0.19, 90, 0.14), (1, 0.60, 0.19, 150, 0.067))

    def _draw_ev_rings(self, painter, cx, cy, radius, accent, red, blue) -> None:
        """EV's own look in the middle: the logo as six rings that each turn on their own, around a pulsing core."""
        t = self._ring_t
        pulse = 0.85 + 0.15 * math.sin(t * 2.6)
        painter.save()
        painter.translate(cx, cy)
        glow = QRadialGradient(QPointF(0, 0), radius * 1.05)
        g = QColor(accent)
        g.setAlpha(int(70 + 40 * pulse))
        glow.setColorAt(0.0, g)
        g.setAlpha(0)
        glow.setColorAt(1.0, g)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(glow))
        painter.drawEllipse(QPointF(0, 0), radius * 1.05, radius * 1.05)
        for which, rx, ry, tilt, turns in self._EV_RINGS:
            colour = QColor(red if which == 0 else blue)
            painter.save()
            painter.rotate(tilt + 360.0 * turns * t)
            colour.setAlpha(235)
            painter.setPen(QPen(colour, max(2.0, radius * 0.035)))
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(QPointF(0, 0), radius * rx, radius * ry)
            painter.setPen(Qt.NoPen)
            painter.setBrush(colour)
            painter.drawEllipse(QPointF(radius * rx, 0), radius * 0.05, radius * 0.05)
            painter.restore()
        core = QColor("#eaffff")
        painter.setPen(Qt.NoPen)
        painter.setBrush(core)
        painter.drawEllipse(QPointF(0, 0), radius * 0.1 * pulse, radius * 0.1 * pulse)
        painter.restore()

    def _draw_ev_avatar(self, painter, cx, cy, radius, accent, red, blue) -> None:
        """EV's own reactor, in the same family as the other characters but unmistakably EV: a glass disc with a rim lit red on one
        half and blue on the other, a ring of red and blue ticks turning one way, eight steel plates with lit slots turning the
        other way, and in the middle the six rings of the EV logo, each turning on its own, around a white-blue core."""
        from PySide6.QtGui import QPainterPath
        t = self._ring_t
        pulse = 0.5 + 0.5 * math.sin(self._pulse_phase * 2 * math.pi)
        spin = t * 20.0
        rc, bc = QColor(red), QColor(blue)
        if self._state == AIState.ERROR:
            rc = bc = QColor("#FF5252")
        painter.save()
        painter.translate(cx, cy)
        # drawn a little smaller than the widget so the glow fades out completely inside it (a halo that reaches the
        # edge of the widget is cut off in a straight line and looks like a picture)
        painter.scale(radius / 120.0 * 0.86, radius / 120.0 * 0.86)
        # two soft halos: red on the left, blue on the right (the farthest reach is 134 units * 0.86 = 115 of 120)
        for col, dx in ((rc, -10), (bc, 10)):
            halo = QRadialGradient(QPointF(dx, 0), 124)
            c1 = QColor(col)
            c1.setAlpha(int(70 + 40 * pulse))
            halo.setColorAt(0.0, c1)
            halo.setColorAt(0.80, c1)
            c2 = QColor(col)
            c2.setAlpha(0)
            halo.setColorAt(1.0, c2)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(halo))
            painter.drawEllipse(QPointF(dx, 0), 124, 124)
        # dark glass disc
        disc = QRadialGradient(QPointF(0, -18), 118)
        disc.setColorAt(0.0, QColor(22, 28, 42))
        disc.setColorAt(1.0, QColor(4, 7, 14))
        painter.setBrush(QBrush(disc))
        painter.setPen(QPen(QColor(150, 164, 184), 2.2))
        painter.drawEllipse(QPointF(0, 0), 112, 112)
        # the rim: one half red, one half blue, slowly turning
        painter.setBrush(Qt.NoBrush)
        for col, start in ((rc, 90), (bc, 270)):
            pen = QPen(QColor(col.red(), col.green(), col.blue(), 235), 4.0)
            pen.setCapStyle(Qt.FlatCap)
            painter.setPen(pen)
            painter.drawArc(QRectF(-106, -106, 212, 212), int((start + spin * 0.6) * 16), int(170 * 16))
        # a ring of red and blue ticks, turning the other way
        for n in range(36):
            a = math.radians(n * 10 - spin * 0.8)
            col = rc if n % 2 == 0 else bc
            painter.setPen(QPen(QColor(col.red(), col.green(), col.blue(), 200), 2.2))
            painter.drawLine(QPointF(95 * math.cos(a), 95 * math.sin(a)), QPointF(100 * math.cos(a), 100 * math.sin(a)))
        # eight steel plates, each with a lit slot, turning slowly
        rect_o, rect_i = QRectF(-88, -88, 176, 176), QRectF(-62, -62, 124, 124)
        for n in range(8):
            a0 = n * 45 - spin * 0.3
            path = QPainterPath()
            path.arcMoveTo(rect_o, -a0)
            path.arcTo(rect_o, -a0, -33)
            path.arcTo(rect_i, -a0 - 33, 33)
            path.closeSubpath()
            g = QRadialGradient(QPointF(0, 0), 88)
            g.setColorAt(0.70, QColor(34, 44, 62))
            g.setColorAt(1.0, QColor(96, 112, 138))
            edge = rc if n % 2 == 0 else bc
            painter.setPen(QPen(QColor(edge.red(), edge.green(), edge.blue(), 220), 1.5))
            painter.setBrush(QBrush(g))
            painter.drawPath(path)
            m = math.radians(a0 + 16.5)
            painter.setPen(QPen(QColor(edge.red(), edge.green(), edge.blue(), 240), 2.4))
            painter.drawLine(QPointF(70 * math.cos(m), 70 * math.sin(m)), QPointF(80 * math.cos(m), 80 * math.sin(m)))
        # the logo: six rings that each turn on their own, inside a dark well
        painter.setBrush(QColor(4, 8, 16))
        painter.setPen(QPen(QColor(120, 134, 156), 1.6))
        painter.drawEllipse(QPointF(0, 0), 58, 58)
        for which, rx, ry, tilt, turns in self._EV_RINGS:
            colour = QColor(rc if which == 0 else bc)
            colour.setAlpha(240)
            painter.save()
            painter.rotate(tilt + 360.0 * turns * t)
            painter.setPen(QPen(colour, 2.2))
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(QPointF(0, 0), 52 * rx, 52 * ry)
            painter.setPen(Qt.NoPen)
            painter.setBrush(colour)
            painter.drawEllipse(QPointF(52 * rx, 0), 2.6, 2.6)
            painter.restore()
        # white-blue core
        cr = 18 + 4 * pulse
        core = QRadialGradient(QPointF(0, 0), cr)
        core.setColorAt(0.0, QColor(255, 255, 255, 255))
        core.setColorAt(0.5, QColor(190, 240, 255, 230))
        core.setColorAt(1.0, QColor(120, 200, 255, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(core))
        painter.drawEllipse(QPointF(0, 0), cr, cr)
        painter.restore()

    def _draw_core(self, painter, cx, cy, radius, accent):
        """Bright pulsing point where everything crosses."""
        pulse = 0.5 + 0.5 * math.sin(self._pulse_phase * 2 * math.pi)

        # Soft glow halo
        glow = QColor(accent)
        glow.setAlpha(60)
        glow_r = radius * 0.22 + pulse * 10
        painter.setPen(Qt.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(QPointF(cx, cy), glow_r, glow_r)

        # Bright center point
        core_color = QColor(accent).lighter(130)
        core_color.setAlpha(230)
        inner_radius = radius * 0.08 + pulse * 3
        painter.setBrush(core_color)
        painter.drawEllipse(QPointF(cx, cy), inner_radius, inner_radius)
