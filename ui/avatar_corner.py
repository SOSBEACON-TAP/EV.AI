"""
ui/avatar_corner.py
----------------------
The AI BOT button of every mode turns EV into this: the app window goes away and only the mode's face (the round avatar) stays in the corner of
the screen, always on top. It does not take the screen: you can keep working.

  * Press and release Ctrl on its own (not Ctrl+C and so on) -> a small command box opens next to the avatar. Type, Enter; the answer shows
    in a bubble above the avatar (and is spoken as usual). Ctrl again, or Esc, puts the box away.
  * Drag the avatar to move it. Double-click it (or the small expand button) to bring the full app back.

The Ctrl key is read with a quick check of the keyboard state while the avatar is on screen (Windows). Nothing is recorded or stored.
"""
from __future__ import annotations

import sys
import time

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from core.state import AIState
from ui.animations import AICoreWidget

_AVATAR = 104
_MODIFIER_KEYS = {0x10, 0x11, 0x12, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5, 0x5B, 0x5C}


def _key_down(vk: int) -> bool:
    import ctypes
    return bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)


def ctrl_tap_step(state: dict, ctrl_down: bool, other_down: bool, now: float, max_hold: float = 0.7) -> bool:
    """One look at the keyboard. True exactly when Ctrl was pressed and released alone, quickly (a tap)."""
    if ctrl_down:
        if not state.get("down"):
            state.update(down=True, t0=now, other=False)
        if other_down:
            state["other"] = True
        return False
    tap = bool(state.get("down")) and not state.get("other") and (now - state.get("t0", now)) <= max_hold
    state["down"] = False
    return tap


class AvatarCorner(QWidget):
    submitted = Signal(str)
    restore_requested = Signal()
    mic_requested = Signal()
    _SIDE_MARGIN = 18

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self._drag_from: QPoint | None = None
        self._moved = False
        self._anchor: QPoint | None = None            # bottom-right corner of the window, kept when it grows or shrinks
        self._tap: dict = {}

        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(6)
        self.bubble = QLabel("")
        self.bubble.setWordWrap(True)
        self.bubble.setMaximumWidth(280)
        self.bubble.setStyleSheet("QLabel{background:rgba(10,14,22,225);color:#E8EEF8;border:1px solid rgba(255,255,255,50);"
                                  "border-radius:10px;padding:8px 10px;font-size:12px;}")
        self.bubble.setVisible(False)
        lay.addWidget(self.bubble, alignment=Qt.AlignRight)
        self.box = QLineEdit()
        self.box.setPlaceholderText("Ask EV…  (Enter to send, Esc to close)")
        self.box.setMinimumWidth(260)
        self.box.setStyleSheet("QLineEdit{background:rgba(10,14,22,235);color:white;border:1px solid rgba(255,255,255,70);"
                               "border-radius:8px;padding:6px 8px;font-size:12px;}")
        self.box.setVisible(False)
        self.box.returnPressed.connect(self._submit)
        lay.addWidget(self.box, alignment=Qt.AlignRight)
        row = QHBoxLayout()
        row.addStretch(1)
        self.mic = QPushButton("🎤")
        self.mic.setToolTip("Voice on or off: when it is on, whatever you say is a command")
        self.mic.setCheckable(True)
        self.mic.setFixedSize(22, 22)
        self.mic.setStyleSheet("QPushButton{background:rgba(255,255,255,30);color:white;border:none;border-radius:11px;}"
                               "QPushButton:hover{background:rgba(255,255,255,70);}QPushButton:checked{background:rgba(220,60,60,200);}")
        self.mic.clicked.connect(self.mic_requested.emit)
        row.addWidget(self.mic)
        expand = QPushButton("⤢")
        expand.setToolTip("Bring the full app back")
        expand.setFixedSize(22, 22)
        expand.setStyleSheet("QPushButton{background:rgba(255,255,255,30);color:white;border:none;border-radius:11px;}"
                             "QPushButton:hover{background:rgba(255,255,255,70);}")
        expand.clicked.connect(self.restore_requested.emit)
        row.addWidget(expand)
        lay.addLayout(row)
        self.core = AICoreWidget()
        self.core.setFixedSize(_AVATAR, _AVATAR)
        self.core.setAttribute(Qt.WA_TransparentForMouseEvents, True)   # the window handles drag and double-click
        lay.addWidget(self.core, alignment=Qt.AlignRight)

        self._bubble_timer = QTimer(self)
        self._bubble_timer.setSingleShot(True)
        self._bubble_timer.timeout.connect(lambda: (self.bubble.setVisible(False), self._fit()))
        self._poll = QTimer(self)
        self._poll.setInterval(50)
        self._poll.timeout.connect(self._look_at_keys)

    # ---- public ------------------------------------------------------------------------------------------------
    def set_face(self, key) -> None:
        self.core.set_face(key)

    def set_state(self, state: AIState) -> None:
        self.core.set_state(state)

    def set_mic_active(self, on: bool) -> None:
        self.mic.setChecked(bool(on))

    def set_reply(self, text: str) -> None:
        text = " ".join((text or "").split())
        if not text:
            return
        self.bubble.setText(text if len(text) <= 260 else text[:257] + "…")
        self.bubble.setVisible(True)
        self._fit()
        self._bubble_timer.start(max(9000, min(30000, len(text) * 60)))

    def show_in_corner(self) -> None:
        if self._anchor is None:
            g = QGuiApplication.primaryScreen().availableGeometry()
            self._anchor = QPoint(g.right() - self._SIDE_MARGIN, g.bottom() - self._SIDE_MARGIN)
        self.show()
        self._fit()

    def toggle_box(self) -> None:
        show = not self.box.isVisible()
        self.box.setVisible(show)
        self._fit()
        if show:
            self.raise_()
            self.activateWindow()
            self.box.setFocus()
        else:
            self.box.clearFocus()

    # ---- internals -----------------------------------------------------------------------------------------------
    def _fit(self) -> None:
        self.adjustSize()
        if self._anchor is not None:
            self.move(self._anchor.x() - self.width(), self._anchor.y() - self.height())

    def _submit(self) -> None:
        text = self.box.text().strip()
        self.box.clear()
        self.box.setVisible(False)
        self._fit()
        if text:
            self.submitted.emit(text)

    def showEvent(self, e) -> None:  # noqa: N802
        super().showEvent(e)
        if sys.platform == "win32":
            self._poll.start()

    def hideEvent(self, e) -> None:  # noqa: N802
        self._poll.stop()
        self.box.setVisible(False)
        super().hideEvent(e)

    def _look_at_keys(self) -> None:
        try:
            ctrl = _key_down(0x11)
            other = False
            if ctrl:
                other = any(_key_down(vk) for vk in range(1, 255) if vk not in _MODIFIER_KEYS)
            if ctrl_tap_step(self._tap, ctrl, other, time.monotonic()):
                self.toggle_box()
        except Exception:
            self._poll.stop()

    def keyPressEvent(self, e) -> None:  # noqa: N802
        if e.key() == Qt.Key_Escape and self.box.isVisible():
            self.toggle_box()
            return
        super().keyPressEvent(e)

    def mousePressEvent(self, e) -> None:  # noqa: N802
        if e.button() == Qt.LeftButton:
            self._drag_from = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._moved = False

    def mouseMoveEvent(self, e) -> None:  # noqa: N802
        if self._drag_from is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag_from)
            self._moved = True

    def mouseReleaseEvent(self, e) -> None:  # noqa: N802
        if self._moved:
            self._anchor = self.frameGeometry().bottomRight()
        self._drag_from = None

    def mouseDoubleClickEvent(self, e) -> None:  # noqa: N802
        self.restore_requested.emit()
