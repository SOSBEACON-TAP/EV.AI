"""The unlock animation: a green dial (like a certain alien watch) spins up, flashes, and "MASTER CONTROL UNLOCKED" appears."""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPolygonF, QRadialGradient
from PySide6.QtWidgets import QWidget

TOTAL = 3.6          # seconds
GREEN = QColor(88, 255, 64)
DARK = QColor(8, 20, 8)


def _ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


class MasterControlFx(QWidget):
    """A see-through overlay over the main window. Create it and call start(); it removes itself when done."""

    def __init__(self, parent: QWidget | None = None, text: str = "MASTER CONTROL", sub: str = "UNLOCKED"):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        if parent is not None:
            self.setGeometry(parent.rect())
        self._text, self._sub = text, sub
        self._t0 = time.monotonic()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    def start(self) -> None:
        self._t0 = time.monotonic()
        self.show()
        self.raise_()
        self._timer.start(16)

    def _tick(self) -> None:
        if time.monotonic() - self._t0 >= TOTAL:
            self._timer.stop()
            self.hide()
            self.deleteLater()
            return
        self.update()

    def paintEvent(self, _e) -> None:  # noqa: N802
        t = time.monotonic() - self._t0
        w, h = self.width(), self.height()
        c = QPointF(w / 2, h / 2)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        fade_in = _ease(t / 0.35)
        fade_out = 1.0 if t < TOTAL - 0.6 else max(0.0, (TOTAL - t) / 0.6)
        a = fade_in * fade_out
        p.fillRect(self.rect(), QColor(0, 10, 0, int(190 * a)))

        r = min(w, h) * 0.22 * (0.55 + 0.45 * _ease(t / 0.7))
        # the glow
        g = QRadialGradient(c, r * 2.2)
        g.setColorAt(0.0, QColor(88, 255, 64, int(150 * a)))
        g.setColorAt(1.0, QColor(88, 255, 64, 0))
        p.setBrush(QBrush(g))
        p.setPen(Qt.NoPen)
        p.drawEllipse(c, r * 2.2, r * 2.2)

        # the dial: an outer ring that spins, then a lens that "pops up" at 1.1 s
        p.setBrush(QBrush(DARK))
        p.setPen(QPen(QColor(GREEN.red(), GREEN.green(), GREEN.blue(), int(255 * a)), 6))
        p.drawEllipse(c, r, r)
        p.setBrush(Qt.NoBrush)
        spin = t * 260
        for k in range(12):
            ang = math.radians(spin + k * 30)
            p1 = QPointF(c.x() + math.cos(ang) * r * 0.86, c.y() + math.sin(ang) * r * 0.86)
            p2 = QPointF(c.x() + math.cos(ang) * r * 0.97, c.y() + math.sin(ang) * r * 0.97)
            p.setPen(QPen(QColor(120, 255, 100, int(220 * a)), 3))
            p.drawLine(p1, p2)
        p.setPen(QPen(QColor(88, 255, 64, int(160 * a)), 2, Qt.DashLine))
        p.drawEllipse(c, r * 0.72, r * 0.72)

        # the hourglass symbol, which slams in at about 1.1 s
        pop = _ease((t - 0.9) / 0.35)
        if pop > 0:
            s = r * 0.5 * pop
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(QColor(210, 255, 205, int(255 * a))))
            p.drawPolygon(QPolygonF([QPointF(c.x() - s, c.y() - s), QPointF(c.x() + s, c.y() - s), c]))
            p.drawPolygon(QPolygonF([QPointF(c.x() - s, c.y() + s), QPointF(c.x() + s, c.y() + s), c]))

        # the flash when the lens locks open
        fl = 1.0 - abs((t - 1.55) / 0.22)
        if fl > 0:
            p.fillRect(self.rect(), QColor(200, 255, 190, int(235 * fl)))

        # the words
        tx = _ease((t - 1.7) / 0.5)
        if tx > 0:
            f = QFont("Segoe UI", max(10, int(min(w, h) * 0.055)), QFont.Black)
            f.setLetterSpacing(QFont.AbsoluteSpacing, 6)
            p.setFont(f)
            p.setPen(QColor(120, 255, 100, int(255 * tx * fade_out)))
            p.drawText(QRectF(0, c.y() + r * 1.25, w, 60), Qt.AlignCenter, self._text)
            f2 = QFont("Segoe UI", max(9, int(min(w, h) * 0.032)), QFont.Bold)
            f2.setLetterSpacing(QFont.AbsoluteSpacing, 10)
            p.setFont(f2)
            p.setPen(QColor(220, 255, 215, int(255 * tx * fade_out)))
            p.drawText(QRectF(0, c.y() + r * 1.25 + 56, w, 40), Qt.AlignCenter, self._sub)
        p.end()
