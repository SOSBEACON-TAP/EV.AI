"""
ui/onboarding_widgets.py
------------------------
The building blocks of the sign-in / setup screens (ui/onboarding.py): the dark glass backdrop, switches, the
password-strength bar, the step indicator, form fields with an error line, and a helper that runs slow work (hashing,
the network) off the GUI thread and hands the answer back on it.

Kept apart from the screens so the Settings account panel can use the same pieces.
"""
from __future__ import annotations

import math
import os
import threading
import traceback

from PySide6.QtCore import QBuffer, QIODevice, QObject, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QBrush, QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient,
)
from PySide6.QtWidgets import (
    QCheckBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

CYAN = "#4cc9f0"
ICE = "#a8ecff"
BLUE = "#3a86ff"
RED = "#ff5470"
GREEN = "#47e6a0"
AMBER = "#ffc857"
TEXT = "#e8f6ff"
MUTED = "#86a3b8"
BG0 = "#04070d"
BG1 = "#0a1626"

# One stylesheet for every screen of the sign-in window. It is set on the window's content (not on the window itself),
# so message boxes and file pickers opened from it keep the normal look.
QSS = """
QWidget { background: transparent; color: #e8f6ff; font-family: "Segoe UI Variable", "Segoe UI", sans-serif; font-size: 13px; }
QLabel { background: transparent; }
QLabel[role="h1"] { font-size: 27px; font-weight: 600; color: #ffffff; }
QLabel[role="brand"] { font-size: 30px; font-weight: 700; color: #ffffff; }
QLabel[role="h2"] { font-size: 16px; font-weight: 600; color: #ffffff; }
QLabel[role="sub"] { color: #8fb0c4; font-size: 13px; }
QLabel[role="hint"] { color: #6f8aa0; font-size: 11px; }
QLabel[role="label"] { color: #9fc4d9; font-size: 11px; font-weight: 600; letter-spacing: 1px; }
QLabel[role="err"] { color: #ff6b81; font-size: 12px; }
QLabel[role="ok"] { color: #47e6a0; font-size: 12px; }
QLabel[role="code"] { font-family: "Cascadia Mono", "Consolas", monospace; font-size: 15px; color: #d6f6ff;
                      background: rgba(6, 14, 24, 210); border: 1px solid rgba(76, 201, 240, 70); border-radius: 9px; padding: 9px 10px; }
QFrame#card { background: rgba(12, 24, 40, 168); border: 1px solid rgba(76, 201, 240, 55); border-radius: 16px; }
QFrame#line { background: rgba(76, 201, 240, 40); max-height: 1px; min-height: 1px; border: none; }
QLineEdit, QComboBox, QSpinBox { background: rgba(6, 14, 24, 205); border: 1px solid rgba(76, 201, 240, 70); border-radius: 10px;
                                 padding: 8px 12px; min-height: 20px; selection-background-color: #3a86ff; color: #ffffff; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus { border: 1px solid #4cc9f0; background: rgba(8, 22, 38, 235); }
QLineEdit[invalid="true"], QComboBox[invalid="true"] { border: 1px solid #ff6b81; }
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled { color: #5b7487; }
QComboBox::drop-down { border: none; width: 28px; }
QComboBox QAbstractItemView { background: #0b1a2b; color: #e8f6ff; border: 1px solid rgba(76, 201, 240, 90);
                              selection-background-color: rgba(58, 134, 255, 130); outline: none; }
QSpinBox::up-button, QSpinBox::down-button { width: 0; border: none; }
QPushButton { background: rgba(76, 201, 240, 22); border: 1px solid rgba(76, 201, 240, 90); border-radius: 10px;
              padding: 9px 18px; color: #d6f3ff; font-weight: 600; }
QPushButton:hover { background: rgba(76, 201, 240, 50); }
QPushButton:pressed { background: rgba(76, 201, 240, 80); }
QPushButton:disabled { color: #5b7487; border: 1px solid rgba(76, 201, 240, 30); background: rgba(76, 201, 240, 8); }
QPushButton#primary { border: none; color: #04121c; padding: 11px 22px;
                      background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4cc9f0, stop:1 #3a86ff); }
QPushButton#primary:hover { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7adcf7, stop:1 #5a9bff); }
QPushButton#primary:disabled { background: rgba(76, 201, 240, 38); color: #5b7487; }
QPushButton#link { background: transparent; border: none; color: #7fd9f7; padding: 2px 4px; font-weight: 500; }
QPushButton#link:hover { color: #ffffff; }
QPushButton#chip { border-radius: 15px; padding: 7px 15px; font-weight: 500; }
QPushButton#chip:checked { background: rgba(76, 201, 240, 78); border: 1px solid #4cc9f0; color: #ffffff; }
QPushButton#choice { background: rgba(6, 14, 24, 170); border: 1px solid rgba(76, 201, 240, 50); border-radius: 12px;
                     padding: 0; text-align: left; }
QPushButton#choice:hover { background: rgba(76, 201, 240, 26); border: 1px solid rgba(76, 201, 240, 120); }
QPushButton#choice:checked { background: rgba(76, 201, 240, 46); border: 1px solid #4cc9f0; }
QLabel[role="ct"] { font-size: 14px; font-weight: 600; color: #ffffff; }
QLabel[role="cd"] { color: #8fb0c4; font-size: 12px; }
QPushButton#winbtn { background: transparent; border: none; border-radius: 8px; padding: 4px 10px; color: #8fb0c4; font-size: 15px; }
QPushButton#winbtn:hover { background: rgba(255, 255, 255, 25); color: #ffffff; }
QPushButton#closebtn { background: transparent; border: none; border-radius: 8px; padding: 4px 10px; color: #8fb0c4; font-size: 15px; }
QPushButton#closebtn:hover { background: rgba(255, 84, 112, 170); color: #ffffff; }
QScrollArea { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 8px; margin: 2px; }
QScrollBar::handle:vertical { background: rgba(76, 201, 240, 80); border-radius: 4px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QToolTip { background: #0b1a2b; color: #e8f6ff; border: 1px solid rgba(76, 201, 240, 90); padding: 4px 6px; }
"""


# ------------------------------------------------------------------ the window background
class Backdrop(QWidget):
    """A dark glass window: deep gradient, a faint grid, slow neon glows and a thin glowing edge. Meant to be a frameless,
    translucent top-level window."""
    RADIUS = 22
    # colour, centre x, centre y (fractions of the window), radius (fraction of the longer side), peak alpha
    _GLOWS = (("#3a86ff", 0.15, 0.20, 0.55, 70), ("#4cc9f0", 0.85, 0.85, 0.50, 54), ("#ff5470", 0.55, 0.05, 0.38, 26))

    def __init__(self, parent=None):
        super().__init__(parent)
        self._t = 0.0
        self._bg_timer = QTimer(self)
        self._bg_timer.timeout.connect(self._bg_tick)
        self._bg_timer.start(45)

    def _bg_tick(self) -> None:
        self._t += 0.045
        if self.isVisible():
            self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing)
            w, h = self.width(), self.height()
            path = QPainterPath()
            path.addRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), self.RADIUS, self.RADIUS)
            base = QLinearGradient(0, 0, w, h)
            base.setColorAt(0.0, QColor(BG1))
            base.setColorAt(1.0, QColor(BG0))
            p.fillPath(path, QBrush(base))
            p.setClipPath(path)
            for i, (colour, fx, fy, rad, alpha) in enumerate(self._GLOWS):
                cx = w * (fx + 0.05 * math.sin(self._t * 0.6 + i * 2.1))
                cy = h * (fy + 0.05 * math.cos(self._t * 0.45 + i * 1.7))
                grad = QRadialGradient(QPointF(cx, cy), rad * max(w, h))
                inner = QColor(colour)
                inner.setAlpha(alpha)
                outer = QColor(colour)
                outer.setAlpha(0)
                grad.setColorAt(0.0, inner)
                grad.setColorAt(1.0, outer)
                p.fillRect(self.rect(), QBrush(grad))
            pen = QPen(QColor(76, 201, 240, 13))
            pen.setWidth(1)
            p.setPen(pen)
            for x in range(0, w, 40):
                p.drawLine(x, 0, x, h)
            for y in range(0, h, 40):
                p.drawLine(0, y, w, y)
            sweep = (self._t * 40.0) % (h + 160) - 80          # a faint scan line drifting down
            band = QLinearGradient(0, sweep - 60, 0, sweep + 60)
            clear = QColor(76, 201, 240, 0)
            glow = QColor(76, 201, 240, 16)
            band.setColorAt(0.0, clear)
            band.setColorAt(0.5, glow)
            band.setColorAt(1.0, clear)
            p.fillRect(QRectF(0, sweep - 60, w, 120), QBrush(band))
            p.setClipping(False)
            edge = QPen(QColor(76, 201, 240, 95))
            edge.setWidthF(1.2)
            p.setPen(edge)
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
        finally:
            p.end()


# ------------------------------------------------------------------ switches and check boxes
class _Toggle(QCheckBox):
    """Shared behaviour: the whole row is clickable, and the text is drawn by us so it matches the look."""
    GAP = 12

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(28)

    def _box_width(self) -> int:
        return 40

    def sizeHint(self) -> QSize:
        return QSize(self._box_width() + self.GAP + self.fontMetrics().horizontalAdvance(self.text()) + 4, 30)

    def minimumSizeHint(self) -> QSize:
        return QSize(self._box_width() + self.GAP + 20, 28)

    def hitButton(self, pos) -> bool:
        return self.rect().contains(pos)

    def _draw_text(self, p: QPainter) -> None:
        p.setPen(QColor(TEXT if self.isEnabled() else "#5b7487"))
        left = self._box_width() + self.GAP
        p.drawText(QRectF(left, 0, max(0, self.width() - left), self.height()),
                   int(Qt.AlignVCenter | Qt.AlignLeft | Qt.TextWordWrap), self.text())


class Switch(_Toggle):
    """An on/off switch with a label."""

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing)
            track = QRectF(0, (self.height() - 22) / 2.0, 40, 22)
            on = self.isChecked()
            colour = QColor(CYAN if on else "#2a3b4d")
            if not self.isEnabled():
                colour.setAlpha(90)
            p.setPen(Qt.NoPen)
            p.setBrush(colour)
            p.drawRoundedRect(track, 11, 11)
            knob_x = track.right() - 19 if on else track.left() + 3
            p.setBrush(QColor("#ffffff" if on else "#9db3c4"))
            p.drawEllipse(QRectF(knob_x, track.top() + 3, 16, 16))
            self._draw_text(p)
        finally:
            p.end()


class Check(_Toggle):
    """A tick box with a label (for the things that must be agreed to)."""

    def _box_width(self) -> int:
        return 20

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing)
            box = QRectF(0.5, (self.height() - 20) / 2.0 + 0.5, 19, 19)
            on = self.isChecked()
            edge = QPen(QColor(CYAN if on else "#4a6b82"))
            edge.setWidthF(1.4)
            p.setPen(edge)
            p.setBrush(QColor(CYAN) if on else QColor(6, 14, 24, 205))
            p.drawRoundedRect(box, 6, 6)
            if on:
                tick = QPen(QColor("#04121c"))
                tick.setWidthF(2.4)
                tick.setCapStyle(Qt.RoundCap)
                tick.setJoinStyle(Qt.RoundJoin)
                p.setPen(tick)
                p.setBrush(Qt.NoBrush)
                path = QPainterPath()
                path.moveTo(box.left() + 5, box.center().y() + 0.5)
                path.lineTo(box.left() + 8.5, box.center().y() + 4)
                path.lineTo(box.right() - 4.5, box.center().y() - 3.5)
                p.drawPath(path)
            self._draw_text(p)
        finally:
            p.end()


# ------------------------------------------------------------------ progress and strength
class Steps(QWidget):
    """The row of glowing segments that shows how far through the sign-up someone is."""

    def __init__(self, count: int = 5, parent=None):
        super().__init__(parent)
        self._count, self._index = max(1, count), 0
        self.setFixedHeight(10)

    def set_steps(self, count: int, index: int) -> None:
        self._count, self._index = max(1, count), max(0, min(index, count - 1))
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing)
            gap = 6.0
            seg = (self.width() - gap * (self._count - 1)) / self._count
            p.setPen(Qt.NoPen)
            for i in range(self._count):
                colour = QColor(CYAN if i <= self._index else "#1d3347")
                if i == self._index:
                    colour = QColor(ICE)
                p.setBrush(colour)
                p.drawRoundedRect(QRectF(i * (seg + gap), 3, seg, 4), 2, 2)
        finally:
            p.end()


class StrengthBar(QWidget):
    """Four segments and a word under a password box."""
    _COLOURS = ("#ff5470", "#ff8a5c", "#ffc857", CYAN, GREEN)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._score, self._word = 0, ""
        self.setFixedHeight(18)

    def set_strength(self, score: int, word: str) -> None:
        self._score, self._word = max(0, min(4, int(score))), word
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing)
            gap, seg_w = 5.0, 46.0
            p.setPen(Qt.NoPen)
            for i in range(4):
                colour = QColor(self._COLOURS[self._score] if self._word and i < max(1, self._score) else "#1d3347")
                p.setBrush(colour)
                p.drawRoundedRect(QRectF(i * (seg_w + gap), 6, seg_w, 4), 2, 2)
            if self._word:
                p.setPen(QColor(self._COLOURS[self._score]))
                p.drawText(QRectF(4 * (seg_w + gap) + 4, 0, 120, 16), int(Qt.AlignVCenter | Qt.AlignLeft), self._word)
        finally:
            p.end()


# ------------------------------------------------------------------ small constructors
def make_label(text: str = "", role: str = "", wrap: bool = True) -> QLabel:
    label = QLabel(text)
    if role:
        label.setProperty("role", role)
    label.setWordWrap(wrap)
    label.setTextInteractionFlags(Qt.NoTextInteraction)
    return label


def make_button(text: str, name: str = "", handler=None) -> QPushButton:
    """`handler` is called with no arguments (clicked() would otherwise hand it the 'checked' flag)."""
    button = QPushButton(text)
    if name:
        button.setObjectName(name)
    button.setCursor(Qt.PointingHandCursor)
    if handler is not None:
        button.clicked.connect(lambda _checked=False, _h=handler: _h())
    return button


def make_combo(items, current=None):
    """A drop-down from (label, value) pairs; `current` is the value to select."""
    from PySide6.QtWidgets import QComboBox
    box = QComboBox()
    for label, value in items:
        box.addItem(label, value)
    if current is not None:
        select_data(box, current)
    return box


def select_data(box, value) -> bool:
    index = box.findData(value)
    if index >= 0:
        box.setCurrentIndex(index)
        return True
    return False


def parse_number(text: str):
    """A number typed by a person ('72', '72,5', ' 5.9 '), or None when it isn't one."""
    t = (text or "").strip().replace(",", ".")
    if not t:
        return None
    try:
        value = float(t)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def fmt_wait(seconds: int) -> str:
    seconds = max(0, int(seconds))
    return f"{seconds // 60}:{seconds % 60:02d}" if seconds >= 60 else f"{seconds}s"


def make_chip(text: str, checked: bool = False) -> QPushButton:
    chip = QPushButton(text)
    chip.setObjectName("chip")
    chip.setCheckable(True)
    chip.setChecked(checked)
    chip.setCursor(Qt.PointingHandCursor)
    return chip


def make_line() -> QWidget:
    from PySide6.QtWidgets import QFrame
    line = QFrame()
    line.setObjectName("line")
    line.setFrameShape(QFrame.HLine)
    return line


def repolish(widget: QWidget) -> None:
    """Re-applies the stylesheet after a dynamic property (like invalid) changed."""
    try:
        widget.style().unpolish(widget)
        widget.style().polish(widget)
        widget.update()
    except Exception:                                  # noqa: BLE001 - cosmetic only
        pass


class Field(QWidget):
    """A small label, an input and a line for the problem with it. `input` is whatever widget was passed in."""

    def __init__(self, caption: str, widget: QWidget, hint: str = "", parent=None):
        super().__init__(parent)
        self.input = widget
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(5)
        self._caption = make_label(caption.upper(), "label", wrap=False)
        col.addWidget(self._caption)
        col.addWidget(widget)
        self._hint = make_label(hint, "hint") if hint else None
        if self._hint is not None:
            col.addWidget(self._hint)
        self._err = make_label("", "err")
        self._err.setVisible(False)
        col.addWidget(self._err)

    def set_caption(self, caption: str) -> None:
        self._caption.setText(caption.upper())

    def set_error(self, message: str) -> None:
        self._err.setText(message or "")
        self._err.setVisible(bool(message))
        target = getattr(self.input, "style_target", self.input)      # a PasswordField styles its inner box
        target.setProperty("invalid", bool(message))
        repolish(target)

    def clear_error(self) -> None:
        self.set_error("")


class PasswordField(QWidget):
    """A password box with a Show/Hide button. Same text()/setText()/clear() as a QLineEdit."""
    returnPressed = Signal()

    def __init__(self, placeholder: str = "", parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        self.line = QLineEdit()
        self.line.setEchoMode(QLineEdit.Password)
        self.line.setPlaceholderText(placeholder)
        self.line.setMaxLength(128)
        self.line.returnPressed.connect(self.returnPressed.emit)
        row.addWidget(self.line, 1)
        self._eye = make_button("Show", "link")
        self._eye.setCheckable(True)
        self._eye.setFixedWidth(52)
        self._eye.toggled.connect(self._toggle)
        row.addWidget(self._eye)

    def _toggle(self, shown: bool) -> None:
        self.line.setEchoMode(QLineEdit.Normal if shown else QLineEdit.Password)
        self._eye.setText("Hide" if shown else "Show")

    def text(self) -> str:
        return self.line.text()

    def setText(self, value: str) -> None:
        self.line.setText(value)

    def clear(self) -> None:
        self.line.clear()

    @property
    def style_target(self) -> QWidget:
        return self.line

    def setFocus(self, *args) -> None:
        self.line.setFocus(*args)

    @property
    def textChanged(self):
        return self.line.textChanged


# ------------------------------------------------------------------ slow work off the GUI thread
class Jobs(QObject):
    """Runs functions on background threads and hands each answer back on the GUI thread (a signal from a plain thread
    to this object, which lives on the GUI thread, is delivered there). Threads are daemons, so a sign-in that is still
    waiting for Google when the window closes never keeps EV from quitting."""
    _done = Signal(int, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._next = 0
        self._callbacks: dict = {}
        self._done.connect(self._deliver, Qt.QueuedConnection)

    def run(self, fn, callback) -> int:
        self._next += 1
        job_id = self._next
        self._callbacks[job_id] = callback
        threading.Thread(target=self._work, args=(job_id, fn), daemon=True).start()
        return job_id

    def cancel(self, job_id: int) -> None:
        """Forget the answer when it arrives (the work itself can't be stopped)."""
        self._callbacks.pop(job_id, None)

    def _work(self, job_id: int, fn) -> None:
        try:
            out = fn()
        except Exception as e:                          # noqa: BLE001 - shown to the person, never swallowed
            traceback.print_exc()
            out = e
        self._done.emit(job_id, out)

    def _deliver(self, job_id: int, out) -> None:
        callback = self._callbacks.pop(job_id, None)
        if callback is not None:
            callback(out)


class ChoiceCard(QPushButton):
    """A big selectable card with a title and a line of explanation. Put several in a QButtonGroup to pick one."""

    def __init__(self, title: str, desc: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("choice")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        col = QVBoxLayout(self)
        col.setContentsMargins(16, 10, 16, 10)
        col.setSpacing(2)
        head = make_label(title, "ct")
        head.setAttribute(Qt.WA_TransparentForMouseEvents)          # clicks go to the card, not the text
        col.addWidget(head)
        if desc:
            sub = make_label(desc, "cd")
            sub.setAttribute(Qt.WA_TransparentForMouseEvents)
            col.addWidget(sub)
        self.setMinimumHeight(64 if desc else 46)


def initials(name: str) -> str:
    parts = [p for p in (name or "").replace("@", " ").split() if p]
    if not parts:
        return "EV"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


class Avatar(QWidget):
    """A round profile picture with a thin glowing ring. With no picture it shows the person's initials."""

    def __init__(self, size: int = 96, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._image: QImage | None = None
        self._text = "EV"

    def set_image(self, image: QImage | None) -> None:
        self._image = image if (image is not None and not image.isNull()) else None
        self.update()

    def set_initials(self, name: str) -> None:
        self._text = initials(name)
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            side = min(self.width(), self.height())
            ring = QRectF(2, 2, side - 4, side - 4)
            inner = ring.adjusted(5, 5, -5, -5)
            clip = QPainterPath()
            clip.addEllipse(inner)
            if self._image is not None:
                p.save()
                p.setClipPath(clip)
                p.drawImage(inner, self._image)
                p.restore()
            else:
                fill = QLinearGradient(inner.topLeft(), inner.bottomRight())
                fill.setColorAt(0.0, QColor("#12395c"))
                fill.setColorAt(1.0, QColor("#0a1f36"))
                p.fillPath(clip, QBrush(fill))
                font = QFont(self.font())
                font.setPixelSize(max(12, int(side * 0.30)))
                font.setBold(True)
                p.setFont(font)
                p.setPen(QColor(ICE))
                p.drawText(inner, int(Qt.AlignCenter), self._text)
            edge = QPen(QColor(CYAN))
            edge.setWidthF(2.0)
            p.setPen(edge)
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(ring)
        finally:
            p.end()


def square_png(path: str, size: int = 256):
    """Reads a picture file and returns (png_bytes, image) cropped to a centred square, or (None, message) when it can't
    be used. The saved picture is always a small PNG, whatever the original was."""
    try:
        if os.path.getsize(path) > 25_000_000:
            return None, "That picture is too large. Pick one under 25 MB."
    except OSError as e:
        return None, f"The picture couldn't be opened ({e})."
    image = QImage(path)
    if image.isNull():
        return None, "That file isn't a picture EV can read. Try a PNG or JPG."
    side = min(image.width(), image.height())
    image = image.copy((image.width() - side) // 2, (image.height() - side) // 2, side, side)
    image = image.scaled(size, size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    if not image.save(buf, "PNG"):
        return None, "The picture couldn't be prepared. Try another one."
    return bytes(buf.data()), image


def sized(widget: QWidget, width: int | None = None, height: int | None = None) -> QWidget:
    if width is not None:
        widget.setFixedWidth(width)
    if height is not None:
        widget.setFixedHeight(height)
    return widget


def expanding(widget: QWidget) -> QWidget:
    widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
    return widget
