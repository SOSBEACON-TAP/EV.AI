"""Makes everything inside a side column shrink to the column instead of being wider than it.

The side columns never scroll sideways, so a label or button that insists on its full width was simply cut off at the
right edge. fit() lets text wrap, drop-downs shrink, and buttons and boxes give up their minimum width, for a widget and
everything inside it (call it again after adding more)."""
from PySide6.QtWidgets import (QAbstractButton, QAbstractSpinBox, QComboBox, QLabel, QLineEdit, QSizePolicy, QTextEdit,
                               QWidget)


def fit(root: QWidget, gentle: bool = False) -> None:
    """gentle=True keeps buttons and boxes at their normal width policy (for dialogs and sign-in pages that have
    button rows); only text wrapping and minimum widths change."""
    for w in root.findChildren(QWidget):
        try:
            if isinstance(w, QLabel) and gentle:
                if w.pixmap() is None and len(w.text()) > 28 and not w.text().startswith("<img"):
                    w.setWordWrap(True)
                if w.wordWrap():
                    w.setMinimumWidth(0)
            elif isinstance(w, QLabel):
                if w.pixmap() is None and not w.text().startswith("<img"):
                    w.setWordWrap(True)
                w.setMinimumWidth(0)
                w.setSizePolicy(QSizePolicy.Ignored if w.wordWrap() else w.sizePolicy().horizontalPolicy(),
                                w.sizePolicy().verticalPolicy())
            elif isinstance(w, QComboBox):
                w.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
                w.setMinimumContentsLength(6)
                w.setMinimumWidth(0)
            elif isinstance(w, QAbstractButton) and w.parent() is not None and w.objectName() != "ModeButton":
                w.setMinimumWidth(0)
                if not gentle:
                    w.setSizePolicy(QSizePolicy.Ignored, w.sizePolicy().verticalPolicy())
            elif isinstance(w, (QAbstractSpinBox, QLineEdit)):
                w.setMinimumWidth(0)
                if not gentle:
                    w.setSizePolicy(QSizePolicy.Ignored, w.sizePolicy().verticalPolicy())
            elif isinstance(w, QTextEdit):
                w.setMinimumWidth(0)
        except Exception:                       # a widget that refuses is simply left as it was
            pass
