"""
ui/friends_dialog.py
----------------------
FRIENDS: your friend code, add a friend by their code, accept or block requests, and text or call a friend.
Texts and call invitations are end-to-end encrypted (see core/friends.py).
"""
from __future__ import annotations

import webbrowser

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton,
                               QTextEdit, QVBoxLayout)

from core import friends as fr
from core import user_prefs
from ui.theme import dialog_stylesheet


class FriendsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Friends")
        self.setMinimumSize(640, 640)
        self.setStyleSheet(dialog_stylesheet(user_prefs.get("theme")))
        self.f = fr.get()
        self.f.ensure_identity()
        lay = QVBoxLayout(self)
        head = QLabel("FRIENDS  (other people who use EV AI)")
        head.setObjectName("SectionTitle")
        lay.addWidget(head)

        row = QHBoxLayout()
        row.addWidget(QLabel("Your name"))
        self.name = QLineEdit(self.f.my_name())
        self.name.setPlaceholderText("What your friends see")
        row.addWidget(self.name, 1)
        save = QPushButton("SAVE")
        save.clicked.connect(lambda: (self.f.ensure_identity(self.name.text()), self._say("Saved.")))
        row.addWidget(save)
        lay.addLayout(row)
        row = QHBoxLayout()
        self.code = QLabel(f"Your friend code:  {self.f.my_code()}")
        self.code.setTextInteractionFlags(Qt.TextSelectableByMouse)
        row.addWidget(self.code, 1)
        cp = QPushButton("COPY")
        cp.clicked.connect(lambda: (QApplication.clipboard().setText(self.f.my_code()), self._say("Code copied. Send it to your friend.")))
        row.addWidget(cp)
        lay.addLayout(row)

        row = QHBoxLayout()
        self.add = QLineEdit()
        self.add.setPlaceholderText("Paste a friend's code, for example EVF-AB12C-D34EF-G")
        row.addWidget(self.add, 1)
        go = QPushButton("SEND REQUEST")
        go.clicked.connect(self._request)
        row.addWidget(go)
        lay.addLayout(row)

        lay.addWidget(QLabel("Requests and friends"))
        self.list = QListWidget()
        self.list.setMaximumHeight(150)
        self.list.currentItemChanged.connect(self._picked)
        lay.addWidget(self.list)
        row = QHBoxLayout()
        self.b_accept = QPushButton("ACCEPT")
        self.b_decline = QPushButton("DECLINE")
        self.b_block = QPushButton("BLOCK")
        self.b_remove = QPushButton("REMOVE FRIEND")
        self.b_accept.clicked.connect(self._accept)
        self.b_decline.clicked.connect(lambda: self._decline(False))
        self.b_block.clicked.connect(lambda: self._decline(True))
        self.b_remove.clicked.connect(self._remove)
        for b in (self.b_accept, self.b_decline, self.b_block, self.b_remove):
            row.addWidget(b)
        lay.addLayout(row)

        self.safety = QLabel("")
        lay.addWidget(self.safety)
        self.chat = QTextEdit()
        self.chat.setReadOnly(True)
        lay.addWidget(self.chat, 1)
        row = QHBoxLayout()
        self.msg = QLineEdit()
        self.msg.setPlaceholderText("Write a message")
        self.msg.returnPressed.connect(self._send)
        row.addWidget(self.msg, 1)
        send = QPushButton("SEND")
        send.clicked.connect(self._send)
        call = QPushButton("📞 CALL")
        call.clicked.connect(self._call)
        row.addWidget(send)
        row.addWidget(call)
        lay.addLayout(row)
        self.note = QLabel("")
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        self._t = QTimer(self)
        self._t.timeout.connect(self._fill)
        self._t.start(4000)
        self._fill()

    def _say(self, text: str) -> None:
        self.note.setText(text)

    def _cur(self):
        it = self.list.currentItem()
        return it.data(Qt.UserRole) if it else None

    def _fill(self) -> None:
        keep = self._cur()
        self.list.blockSignals(True)
        self.list.clear()
        order = {"pending_in": 0, "friend": 1, "pending_out": 2, "blocked": 3}
        label = {"pending_in": "  wants to be your friend", "friend": "", "pending_out": "  request sent, waiting", "blocked": "  blocked"}
        for x in sorted(self.f.friends(), key=lambda x: (order[x["state"]], x["name"].lower())):
            it = QListWidgetItem(x["name"] + label[x["state"]])
            it.setData(Qt.UserRole, x["id"])
            self.list.addItem(it)
            if x["id"] == keep:
                self.list.setCurrentItem(it)
        self.list.blockSignals(False)
        self._show()

    def _picked(self, *_):
        self._show()

    def _show(self) -> None:
        fid = self._cur()
        st = self.f.d["friends"].get(fid, {}).get("state") if fid else None
        self.b_accept.setEnabled(st == "pending_in")
        self.b_decline.setEnabled(st in ("pending_in", "pending_out"))
        self.b_block.setEnabled(st in ("pending_in", "friend"))
        self.b_remove.setEnabled(st in ("friend", "blocked"))
        self.b_remove.setText("UNBLOCK" if st == "blocked" else "REMOVE FRIEND")
        if st == "friend":
            self.safety.setText(f"Safety code with this friend: {self.f.safety_code(fid)}   (it must be the same on their screen; "
                                "check it once by voice)")
            lines = [("You: " if h["who"] == "me" else self.f.d["friends"][fid]["name"] + ": ") + h["text"] for h in self.f.history(fid)]
            text = "\n".join(lines)
            if self.chat.toPlainText() != text:
                self.chat.setPlainText(text)
                self.chat.verticalScrollBar().setValue(self.chat.verticalScrollBar().maximum())
        else:
            self.safety.setText("")
            self.chat.setPlainText("")

    def _request(self) -> None:
        r = self.f.send_request(self.add.text())
        self._say(r.get("error") or "Request sent. They need to accept it in their EV (it can take up to 10 seconds to arrive).")
        if "error" not in r:
            self.add.clear()
        self._fill()

    def _accept(self) -> None:
        r = self.f.accept(self._cur() or "")
        self._say(r.get("error") or f"You and {r['name']} are friends now.")
        self._fill()

    def _decline(self, block: bool) -> None:
        if self._cur():
            self.f.decline(self._cur(), block)
            self._fill()

    def _remove(self) -> None:
        fid = self._cur()
        if not fid:
            return
        if self.f.d["friends"].get(fid, {}).get("state") == "blocked":
            self.f.unblock(fid)
        else:
            self.f.remove(fid)
        self._fill()

    def _send(self) -> None:
        fid = self._cur()
        if not fid:
            self._say("Click a friend first.")
            return
        r = self.f.send_text(fid, self.msg.text())
        if "error" in r:
            self._say(r["error"])
        else:
            self.msg.clear()
            self._say("")
        self._show()

    def _call(self) -> None:
        fid = self._cur()
        if not fid:
            self._say("Click a friend first.")
            return
        r = self.f.start_call(fid)
        if "error" in r:
            self._say(r["error"])
            return
        webbrowser.open(r["url"])
        self._say(f"Ringing {r['name']}. The call room opened in your browser; they join when they press ANSWER.")
