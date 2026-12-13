"""
ui/agenda_dialog.py
---------------------
AGENDA (EV ACTIONS): what is coming up on your Google Calendar, and a small form to add an event.
Needs the Google account linked in Settings (AI, email & voice, GOOGLE). Reading runs in a thread and reports back with a Signal,
because a timer started from a plain thread never fires in Qt.
"""
from __future__ import annotations

import threading
from datetime import datetime

from PySide6.QtCore import QDateTime, Signal
from PySide6.QtWidgets import (QComboBox, QDateTimeEdit, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton,
                               QSpinBox, QVBoxLayout)

from core import google_account as g
from core import user_prefs
from ui.theme import dialog_stylesheet


def _pretty(ev: dict) -> tuple[str, str]:
    """(day heading, line) for one event dictionary from google_account.upcoming_events."""
    start = ev.get("start", "")
    try:
        if ev.get("all_day"):
            d = datetime.fromisoformat(start)
            return d.strftime("%A %d %B"), "All day  " + ev["title"]
        d = datetime.fromisoformat(start.replace("Z", "+00:00")).astimezone()
        return d.strftime("%A %d %B"), d.strftime("%H:%M") + "  " + ev["title"] + (f"   ({ev['where']})" if ev.get("where") else "")
    except ValueError:
        return start[:10], ev.get("title", "")


class AgendaDialog(QDialog):
    _loaded = Signal(list, str)       # events, error message
    _added = Signal(str)              # message

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Agenda")
        self.setMinimumSize(560, 460)
        self.setStyleSheet(dialog_stylesheet(user_prefs.get("theme")))
        lay = QVBoxLayout(self)
        head = QLabel("AGENDA")
        head.setObjectName("SectionTitle")
        lay.addWidget(head)
        self._status = QLabel("")
        self._status.setWordWrap(True)
        lay.addWidget(self._status)

        top = QHBoxLayout()
        self._days = QComboBox()
        for label, n in (("Next 24 hours", 1), ("Next 3 days", 3), ("Next 7 days", 7), ("Next 30 days", 30)):
            self._days.addItem(label, n)
        self._days.setCurrentIndex(2)
        self._days.currentIndexChanged.connect(self.refresh)
        top.addWidget(self._days)
        top.addStretch(1)
        refresh = QPushButton("REFRESH")
        refresh.clicked.connect(self.refresh)
        top.addWidget(refresh)
        lay.addLayout(top)

        self._list = QListWidget()
        lay.addWidget(self._list, 1)

        lay.addWidget(self._section("ADD AN EVENT"))
        row = QHBoxLayout()
        self._title = QLineEdit()
        self._title.setPlaceholderText("What is it?  e.g. Dentist")
        row.addWidget(self._title, 1)
        self._when = QDateTimeEdit(QDateTime.currentDateTime().addSecs(3600))
        self._when.setCalendarPopup(True)
        self._when.setDisplayFormat("ddd d MMM yyyy  HH:mm")
        row.addWidget(self._when)
        self._len = QSpinBox()
        self._len.setRange(5, 1440)
        self._len.setValue(60)
        self._len.setSuffix(" min")
        row.addWidget(self._len)
        self._add_btn = QPushButton("ADD")
        self._add_btn.clicked.connect(self._add)
        row.addWidget(self._add_btn)
        lay.addLayout(row)

        close = QPushButton("CLOSE")
        close.clicked.connect(self.accept)
        end = QHBoxLayout()
        end.addStretch(1)
        end.addWidget(close)
        lay.addLayout(end)

        self._loaded.connect(self._on_loaded)
        self._added.connect(self._on_added)
        self.refresh()

    @staticmethod
    def _section(text: str) -> QLabel:
        l = QLabel(text)
        l.setObjectName("SectionTitle")
        return l

    def refresh(self) -> None:
        self._list.clear()
        if not g.connected():
            self._status.setText("Your Google account is not linked yet. Open Settings, AI, email & voice, GOOGLE and press SIGN IN WITH GOOGLE.")
            self._add_btn.setEnabled(False)
            return
        self._add_btn.setEnabled(True)
        self._status.setText("Reading your calendar…")
        days = int(self._days.currentData() or 7)

        def work():
            try:
                self._loaded.emit(g.upcoming_events(days, 25), "")
            except Exception as e:
                self._loaded.emit([], str(e))

        threading.Thread(target=work, daemon=True).start()

    def _on_loaded(self, events: list, error: str) -> None:
        self._list.clear()
        if error:
            self._status.setText(error)
            return
        self._status.setText(f"Calendar of {g.account_email() or 'your Google account'}.")
        if not events:
            self._list.addItem("Nothing coming up.")
            return
        last = ""
        for ev in events:
            day, line = _pretty(ev)
            if day != last:
                self._list.addItem(day.upper())
                last = day
            self._list.addItem("   " + line)

    def _add(self) -> None:
        title = self._title.text().strip()
        if not title:
            self._status.setText("Type what the event is first.")
            return
        start = self._when.dateTime().toString("yyyy-MM-ddTHH:mm")
        minutes = self._len.value()
        self._add_btn.setEnabled(False)
        self._status.setText("Adding…")

        def work():
            try:
                r = g.add_event(title, start, minutes)
                self._added.emit(f"Added \"{r.get('title', title)}\" to your calendar.")
            except Exception as e:
                self._added.emit(f"Could not add it: {e}")

        threading.Thread(target=work, daemon=True).start()

    def _on_added(self, message: str) -> None:
        self._add_btn.setEnabled(True)
        self._status.setText(message)
        if message.startswith("Added"):
            self._title.clear()
            self.refresh()
