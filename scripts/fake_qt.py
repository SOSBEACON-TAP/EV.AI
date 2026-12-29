"""A tiny stand-in for PySide6, just real enough to run the logic of the sign-in screens without a display (the build
machine for tests has no Qt). Widgets keep text, checked state, enabled/visible, combo items and signals; painting and
layout do nothing. Not used by the app: only scripts/test_onboarding_ui.py installs it.
"""
from __future__ import annotations

import sys
import types

PENDING_TIMERS: list = []              # QTimer.singleShot callbacks, run by flush_timers()


def flush_timers() -> None:
    while PENDING_TIMERS:
        PENDING_TIMERS.pop(0)()


class _Bound:
    def __init__(self):
        self.slots = []

    def connect(self, fn, *a, **k):
        self.slots.append(fn)

    def disconnect(self, *a):
        self.slots.clear()

    def emit(self, *args):
        for fn in list(self.slots):
            try:
                fn(*args)
            except TypeError:
                fn()


class Signal:
    def __init__(self, *types):
        self.name = None

    def __set_name__(self, owner, name):
        self.name = "_sig_" + name

    def __get__(self, obj, owner=None):
        if obj is None:
            return self
        if self.name not in obj.__dict__:
            obj.__dict__[self.name] = _Bound()
        return obj.__dict__[self.name]


class _Quiet:
    """Anything not modelled: callable, any attribute, returns more of itself."""

    def __init__(self, *a, **k):
        pass

    def __call__(self, *a, **k):
        return _Quiet()

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return _Quiet()

    def __or__(self, other):
        return 0

    def __bool__(self):
        return False

    def __iter__(self):
        return iter(())


class _Enum:
    _n = 0

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        _Enum._n += 1
        value = 1 << (_Enum._n % 20)
        self.__dict__[name] = value
        return value


class QObject:
    def __init__(self, parent=None, *a, **k):
        self._parent = parent
        self._props = {}

    def __getattr__(self, name):
        if name.startswith("__") or name.startswith("_"):
            raise AttributeError(name)
        return _Quiet()

    def setProperty(self, name, value):
        self._props[name] = value

    def property(self, name):
        return self._props.get(name)

    def deleteLater(self):
        pass


class QWidget(QObject):
    def __init__(self, parent=None, *a, **k):
        super().__init__(parent)
        self._visible = True
        self._enabled = True
        self._text = ""
        self._focus = False
        self._layout_items = []

    def setVisible(self, v):
        self._visible = bool(v)

    def isVisible(self):
        return self._visible

    def show(self):
        self._visible = True

    def hide(self):
        self._visible = False

    def close(self):
        ev = types.SimpleNamespace(accepted=True)
        ev.accept = lambda: setattr(ev, "accepted", True)
        ev.ignore = lambda: setattr(ev, "accepted", False)
        if hasattr(self, "closeEvent"):
            self.closeEvent(ev)
        if ev.accepted:
            self._visible = False

    def setEnabled(self, v):
        self._enabled = bool(v)

    def isEnabled(self):
        return self._enabled

    def setFocus(self, *a):
        self._focus = True

    def window(self):
        w = self
        while getattr(w, "_parent", None) is not None:
            w = w._parent
        return w

    def windowHandle(self):
        return None

    def setLayout(self, layout):
        pass

    def style(self):
        return _Quiet()

    def setGraphicsEffect(self, effect):
        self._effect = effect

    def text(self):
        return self._text

    def setText(self, t):
        self._text = str(t)

    def rect(self):
        return _Quiet()

    def width(self):
        return 800

    def height(self):
        return 600


class QLabel(QWidget):
    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self._text = text


class QFrame(QWidget):
    HLine = 1
    NoFrame = 0


class QScrollArea(QFrame):
    def setWidget(self, w):
        self._widget = w


class QStackedWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._pages, self._current = [], None

    def addWidget(self, w):
        self._pages.append(w)
        if self._current is None:
            self._current = w

    def setCurrentWidget(self, w):
        self._current = w

    def currentWidget(self):
        return self._current

    def setCurrentIndex(self, i):
        self._current = self._pages[i]

    def currentIndex(self):
        return self._pages.index(self._current) if self._current in self._pages else -1


class QLineEdit(QWidget):
    Password, Normal = 2, 0
    textChanged = Signal(str)
    returnPressed = Signal()
    editingFinished = Signal()

    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self._ro = False

    def setText(self, t):
        t = str(t)
        changed = t != self._text
        self._text = t
        if changed:
            self.textChanged.emit(t)

    def clear(self):
        self.setText("")

    def setReadOnly(self, v):
        self._ro = bool(v)

    def isReadOnly(self):
        return self._ro


class QAbstractButton(QWidget):
    clicked = Signal(bool)
    toggled = Signal(bool)

    def __init__(self, text="", parent=None):
        if not isinstance(text, str):
            parent, text = text, ""
        super().__init__(parent)
        self._text = text
        self._checkable = False
        self._checked = False

    def setCheckable(self, v):
        self._checkable = bool(v)

    def isCheckable(self):
        return self._checkable

    def isChecked(self):
        return self._checked

    def setChecked(self, v):
        v = bool(v)
        if v != self._checked:
            self._checked = v
            self.toggled.emit(v)

    def click(self):
        if not self._enabled or not self._visible:
            return
        if self._checkable:
            self.setChecked(not self._checked)
        self.clicked.emit(False)


class QPushButton(QAbstractButton):
    pass


class QCheckBox(QAbstractButton):
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self._checkable = True


class QButtonGroup(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._buttons, self._exclusive = [], True

    def setExclusive(self, v):
        self._exclusive = bool(v)

    def addButton(self, b):
        self._buttons.append(b)
        b.toggled.connect(lambda on, me=b: self._on(me, on))

    def _on(self, me, on):
        if on and self._exclusive:
            for other in self._buttons:
                if other is not me and other.isChecked():
                    other._checked = False
                    other.toggled.emit(False)


class QComboBox(QWidget):
    currentIndexChanged = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._items, self._index = [], -1

    def addItem(self, label, data=None):
        self._items.append((label, data))
        if self._index < 0:
            self._index = 0

    def clear(self):
        self._items, self._index = [], -1

    def count(self):
        return len(self._items)

    def findData(self, data):
        for i, (_l, d) in enumerate(self._items):
            if d == data:
                return i
        return -1

    def setCurrentIndex(self, i):
        if 0 <= i < len(self._items) and i != self._index:
            self._index = i
            self.currentIndexChanged.emit(i)

    def currentIndex(self):
        return self._index

    def currentData(self):
        return self._items[self._index][1] if 0 <= self._index < len(self._items) else None

    def currentText(self):
        return self._items[self._index][0] if 0 <= self._index < len(self._items) else ""

    def itemData(self, i):
        return self._items[i][1]


class _Layout(QObject):
    def __init__(self, parent=None):
        super().__init__(parent if not isinstance(parent, QWidget) else None)
        self._items = []

    def _add(self, item):
        self._items.append(item)

    def addWidget(self, w, *a, **k):
        self._add(w)

    def insertWidget(self, i, w, *a, **k):
        self._items.insert(i, w)

    def addLayout(self, l, *a, **k):
        self._add(l)

    def count(self):
        return len(self._items)

    def takeAt(self, i):
        item = self._items.pop(i)
        return types.SimpleNamespace(widget=lambda: item if isinstance(item, QWidget) else None)


class QVBoxLayout(_Layout):
    pass


class QHBoxLayout(_Layout):
    pass


class QGridLayout(_Layout):
    pass


class QStackedLayout(_Layout):
    pass


class QTimer(QObject):
    timeout = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.active = False

    def start(self, ms=0):
        self.active = True

    def stop(self):
        self.active = False

    def tick(self):
        self.timeout.emit()

    @staticmethod
    def singleShot(ms, fn):
        PENDING_TIMERS.append(fn)


class QApplication(QObject):
    _clip = types.SimpleNamespace(text="")

    @staticmethod
    def clipboard():
        c = QApplication._clip
        c.setText = lambda t: setattr(c, "text", t)
        return c

    @staticmethod
    def instance():
        return None


class QGuiApplication(QObject):
    @staticmethod
    def primaryScreen():
        return None


class QFileDialog:
    save_to = ""
    open_from = ""

    @staticmethod
    def getSaveFileName(*a, **k):
        return QFileDialog.save_to, ""

    @staticmethod
    def getOpenFileName(*a, **k):
        return QFileDialog.open_from, ""


class QDialog(QWidget):
    def exec(self):
        return 1

    def accept(self):
        self.accepted_flag = True


class QInputDialog:
    answers: list = []

    @staticmethod
    def getText(*a, **k):
        return QInputDialog.answers.pop(0) if QInputDialog.answers else ("", False)


class QMessageBox(QWidget):
    Yes, Cancel, AcceptRole, DestructiveRole = 1, 2, 3, 4
    reply = 1
    shown: list = []

    @staticmethod
    def warning(*a, **k):
        QMessageBox.shown.append(a[2] if len(a) > 2 else "")
        return QMessageBox.reply

    @staticmethod
    def information(*a, **k):
        QMessageBox.shown.append(a[2] if len(a) > 2 else "")

    def addButton(self, b, *a):
        self._btns = getattr(self, "_btns", [])
        self._btns.append(b)
        return b

    def clickedButton(self):
        return QMessageBox.choose(self._btns)

    choose = staticmethod(lambda btns: btns[0])


class QDesktopServices:
    opened: list = []

    @staticmethod
    def openUrl(url):
        QDesktopServices.opened.append(url)


class QUrl:
    def __init__(self, s=""):
        self.s = s


class QPropertyAnimation(QObject):
    finished = Signal()

    def start(self):
        pass


class QGraphicsOpacityEffect(QObject):
    pass


class QImage:
    def __init__(self, *a):
        pass

    def isNull(self):
        return False


class QBuffer:
    pass


def _module(name, **members):
    mod = types.ModuleType(name)
    mod.__dict__.update(members)
    mod.__getattr__ = lambda attr: type(attr, (QWidget,), {}) if not attr.startswith("__") else (_ for _ in ()).throw(AttributeError(attr))
    return mod


def install() -> None:
    qt = _Enum()
    core = _module("PySide6.QtCore", Qt=qt, Signal=Signal, QObject=QObject, QTimer=QTimer, QUrl=QUrl,
                   QPropertyAnimation=QPropertyAnimation, QEasingCurve=_Enum(), QBuffer=QBuffer, QIODevice=_Enum(),
                   QPointF=_Quiet, QRectF=_Quiet, QSize=_Quiet)
    gui = _module("PySide6.QtGui", QDesktopServices=QDesktopServices, QGuiApplication=QGuiApplication, QImage=QImage,
                  QFont=type("QFont", (), {"AbsoluteSpacing": 1, "__init__": lambda self, *a: None,
                                           "setLetterSpacing": lambda self, *a: None}))
    widgets = _module("PySide6.QtWidgets", QWidget=QWidget, QLabel=QLabel, QFrame=QFrame, QScrollArea=QScrollArea,
                      QStackedWidget=QStackedWidget, QLineEdit=QLineEdit, QPushButton=QPushButton, QCheckBox=QCheckBox,
                      QButtonGroup=QButtonGroup, QComboBox=QComboBox, QVBoxLayout=QVBoxLayout, QHBoxLayout=QHBoxLayout,
                      QGridLayout=QGridLayout, QApplication=QApplication, QFileDialog=QFileDialog,
                      QGraphicsOpacityEffect=QGraphicsOpacityEffect, QDialog=QDialog, QInputDialog=QInputDialog,
                      QMessageBox=QMessageBox, QSizePolicy=_Enum())
    pkg = types.ModuleType("PySide6")
    pkg.QtCore, pkg.QtGui, pkg.QtWidgets = core, gui, widgets
    sys.modules.update({"PySide6": pkg, "PySide6.QtCore": core, "PySide6.QtGui": gui, "PySide6.QtWidgets": widgets})
    # the real start-up screen drags in face recognition and more; the sign-in window only borrows two small widgets
    shim = types.ModuleType("ui.startup_screen")
    shim._SpinLogo = type("_SpinLogo", (QWidget,), {"__init__": lambda self, size=0: QWidget.__init__(self)})
    shim._SegBar = type("_SegBar", (QWidget,), {"setValue": lambda self, v: setattr(self, "value", v),
                                                "set_color": lambda self, c: None})
    sys.modules["ui.startup_screen"] = shim
