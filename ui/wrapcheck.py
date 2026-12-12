"""A check box whose text wraps onto several lines instead of making the window wider than the screen."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QSizePolicy, QWidget


class WrapCheckBox(QWidget):
    def __init__(self, text: str = "", parent=None):
        super().__init__(parent)
        self._cb = QCheckBox()
        self._label = QLabel(text)
        self._label.setWordWrap(True)
        self._label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self._label.setCursor(Qt.PointingHandCursor)
        self._label.mousePressEvent = lambda e: self._cb.isEnabled() and self._cb.toggle()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        lay.addWidget(self._cb, 0, Qt.AlignTop)
        lay.addWidget(self._label, 1)
        self.toggled = self._cb.toggled
        self.stateChanged = self._cb.stateChanged
        self.clicked = self._cb.clicked

    def isChecked(self) -> bool:
        return self._cb.isChecked()

    def setChecked(self, on: bool) -> None:
        self._cb.setChecked(on)

    def toggle(self) -> None:
        self._cb.toggle()

    def text(self) -> str:
        return self._label.text()

    def setText(self, text: str) -> None:
        self._label.setText(text)

    def setEnabled(self, on: bool) -> None:
        super().setEnabled(on)
        self._cb.setEnabled(on)

    def setToolTip(self, tip: str) -> None:
        super().setToolTip(tip)
        self._label.setToolTip(tip)
        self._cb.setToolTip(tip)
