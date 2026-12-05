"""
ui/scheduled_dialog.py
------------------------
SCHEDULED: the emails and WhatsApp messages waiting to be sent later, with a CANCEL button, and what was sent or failed.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout

from core import scheduled_sends as s
from core import user_prefs
from ui.theme import dialog_stylesheet


class ScheduledDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Scheduled messages")
        self.setMinimumSize(560, 380)
        self.setStyleSheet(dialog_stylesheet(user_prefs.get("theme")))
        lay = QVBoxLayout(self)
        head = QLabel("SCHEDULED MESSAGES")
        head.setObjectName("SectionTitle")
        lay.addWidget(head)
        hint = QLabel("EV sends these at their time while it is running. If the computer was off, they go out when EV starts. "
                      "Make one with EMAIL or WHATSAPP (tick Send later), or say \"WhatsApp Mom tomorrow at 9 am: good morning\".")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        self.list = QListWidget()
        lay.addWidget(self.list, 1)
        row = QHBoxLayout()
        cancel = QPushButton("CANCEL SELECTED")
        cancel.clicked.connect(self._cancel)
        clear = QPushButton("CLEAR SENT")
        clear.clicked.connect(lambda: (s.clear_finished(), self._fill()))
        close = QPushButton("CLOSE")
        close.clicked.connect(self.accept)
        for b in (cancel, clear, close):
            row.addWidget(b)
        lay.addLayout(row)
        self._t = QTimer(self)
        self._t.timeout.connect(self._fill)
        self._t.start(5000)
        self._fill()

    def _fill(self) -> None:
        keep = self.list.currentItem().data(Qt.UserRole) if self.list.currentItem() else None
        self.list.clear()
        items = s.recent()
        if not items:
            self.list.addItem("Nothing scheduled.")
        for i in items:
            it = QListWidgetItem(s.describe(i))
            it.setData(Qt.UserRole, i["id"] if i.get("status") == "pending" else "")
            self.list.addItem(it)
            if keep and i["id"] == keep:
                self.list.setCurrentItem(it)

    def _cancel(self) -> None:
        it = self.list.currentItem()
        if it and it.data(Qt.UserRole):
            s.cancel(it.data(Qt.UserRole))
        self._fill()
