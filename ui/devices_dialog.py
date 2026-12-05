"""
ui/devices_dialog.py
----------------------
CONNECTED DEVICES: everything EV is linked to, in one list with its status: this computer, your phone, phone control
(Computer), the Chrome extension, and your Google account. Each row has the action that makes sense for it.
"""
from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout

from core import devices, google_account, user_prefs
from ui.theme import dialog_stylesheet


class _Row(QFrame):
    def __init__(self, title: str):
        super().__init__()
        self.setFrameShape(QFrame.StyledPanel)
        lay = QHBoxLayout(self)
        col = QVBoxLayout()
        self.title = QLabel(title)
        self.title.setObjectName("SectionTitle")
        self.state = QLabel("")
        self.state.setWordWrap(True)
        col.addWidget(self.title)
        col.addWidget(self.state)
        lay.addLayout(col, 1)
        self.buttons = QVBoxLayout()
        lay.addLayout(self.buttons)

    def add_button(self, text: str, fn) -> QPushButton:
        b = QPushButton(text)
        b.clicked.connect(lambda _=False: fn())
        self.buttons.addWidget(b)
        return b

    def set(self, text: str, good: bool | None) -> None:
        dot = {True: "●  ", False: "○  ", None: ""}[good]
        self.state.setText(dot + text)
        self.state.setStyleSheet({True: "color:#7BE0A0;", False: "color:#E8A0A0;", None: ""}[good])


class DevicesDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Connected devices")
        self.setMinimumWidth(520)
        self.setStyleSheet(dialog_stylesheet(user_prefs.get("theme")))
        lay = QVBoxLayout(self)
        head = QLabel("CONNECTED DEVICES")
        head.setObjectName("SectionTitle")
        lay.addWidget(head)

        self.pc = _Row("THIS COMPUTER")
        lay.addWidget(self.pc)
        self.phone = _Row("YOUR PHONE  (EV app)")
        self.phone.add_button("TEST RING", self._ring)
        self.phone.add_button("FIND MY PHONE", self._find)
        self.phone.add_button("DISCONNECT", self._disconnect_phone)
        lay.addWidget(self.phone)
        self.ctrl = _Row("PHONE CONTROL  (Computer)")
        self.ctrl.add_button("OPEN", self._open_compute)
        lay.addWidget(self.ctrl)
        self.chrome = _Row("CHROME EXTENSION")
        self.chrome.add_button("SHOW PAIRING CODE", self._show_code)
        self.chrome.add_button("UNPAIR ALL", self._unpair_chrome)
        lay.addWidget(self.chrome)
        self.google = _Row("GOOGLE ACCOUNT")
        lay.addWidget(self.google)
        close = QPushButton("CLOSE")
        close.clicked.connect(self.accept)
        lay.addWidget(close)

        self.note = QLabel("")
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        self._t = QTimer(self)
        self._t.timeout.connect(self.refresh)
        self._t.start(3000)
        self.refresh()

    # ---- state
    def refresh(self) -> None:
        import app_version
        self.pc.set(f"EV AI {app_version.VERSION} is running.", True)
        dev = devices.connected_id()
        self.phone.set(f"Connected: {devices.mask(dev)}" if dev else "No phone connected. Pair it in Settings, Connected device.", bool(dev))
        try:
            from ui.compute_ui import controller
            c = controller().host
            if c.session_active:
                self.ctrl.set("A phone is controlling this computer right now.", True)
            elif c.is_paired():
                self.ctrl.set("Paired. Waiting for the phone to start a session.", None)
            else:
                self.ctrl.set("No phone is paired for control.", False)
        except Exception:
            self.ctrl.set("Open COMPUTER to pair a phone.", None)
        try:
            from core import browser_bridge
            b = browser_bridge.get()
            if b is None:
                self.chrome.set("The Chrome link is switched off in Settings.", False)
            elif b.connected:
                self.chrome.set(f"Connected ({len(b._tokens)} browser(s) paired).", True)
            elif b._tokens:
                self.chrome.set("Paired, but Chrome is not talking to EV right now (is Chrome open?).", False)
            else:
                self.chrome.set("Not paired. Install the extension and enter the pairing code.", False)
        except Exception:
            self.chrome.set("Unavailable.", False)
        self.google.set(google_account.status(), google_account.connected())

    # ---- actions
    def _say(self, text: str) -> None:
        self.note.setText(text)

    def _ring(self) -> None:
        ok, msg = devices.ring_phone("EV test: your phone is connected.")
        self._say("Sent a test alert to your phone." if ok else msg)

    def _find(self) -> None:
        self._say(devices.find_phone()[1])

    def _disconnect_phone(self) -> None:
        if devices.connected_id() and QMessageBox.question(self, "Disconnect", "Disconnect your phone from EV?") == QMessageBox.Yes:
            devices.disconnect()
            self.refresh()

    def _open_compute(self) -> None:
        from ui.compute_ui import ComputeDialog
        ComputeDialog(self).exec()
        self.refresh()

    def _show_code(self) -> None:
        from core import browser_bridge
        b = browser_bridge.get()
        self._say(f"Type this code in the EV extension: {b.code}" if b else "The Chrome link is switched off in Settings.")

    def _unpair_chrome(self) -> None:
        from core import browser_bridge
        b = browser_bridge.get()
        if b and QMessageBox.question(self, "Unpair", "Unpair every Chrome browser from EV?") == QMessageBox.Yes:
            b.forget_all()
            self.refresh()
