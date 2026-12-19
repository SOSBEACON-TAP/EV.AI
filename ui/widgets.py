"""
ui/widgets.py
--------------
Custom widgets shared across the EV AI dashboard.

HoverButton extends QPushButton with a soft glow (QGraphicsDropShadowEffect)
that animates in on hover and back out on leave.
"""

from PySide6.QtCore import QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QPushButton, QGraphicsDropShadowEffect

_GLOW_COLOR = QColor("#5FD0E8")

class HoverButton(QPushButton):
    """A QPushButton that glows on hover."""

    def __init__(self, text: str = "", parent=None, sound_enabled: bool = False):   # sound_enabled is ignored (hover sound was removed)
        super().__init__(text, parent)

        # Glow effect, starts invisible (blurRadius 0)
        self._glow = QGraphicsDropShadowEffect(self)
        self._glow.setColor(_GLOW_COLOR)
        self._glow.setOffset(0, 0)
        self._glow.setBlurRadius(0)
        self.setGraphicsEffect(self._glow)

        self._anim = QPropertyAnimation(self._glow, b"blurRadius", self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

    def _animate_glow(self, target: float):
        self._anim.stop()
        self._anim.setStartValue(self._glow.blurRadius())
        self._anim.setEndValue(target)
        self._anim.start()

    def enterEvent(self, event):
        self._animate_glow(24)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._animate_glow(0)
        super().leaveEvent(event)
