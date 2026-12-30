"""
ui/games_dialog.py
------------------
The games of GAME MODE. Tic-Tac-Toe and Rock-Paper-Scissors can be played against EV or against an EV friend (the
moves go over the same encrypted Friends channel as chat, see core/friends.py); Snake and Memory match are for one player.
All rules live in core/minigames.py.
"""

from __future__ import annotations

import secrets
import threading
import time

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                               QSizePolicy, QStackedWidget, QVBoxLayout, QWidget)

from core import minigames as G

_QSS = """
QDialog { background: #07140f; }
QLabel { color: #d8f5e4; font-size: 13px; }
QLabel[role="title"] { font-size: 20px; font-weight: 700; color: #3dff9a; letter-spacing: 2px; }
QLabel[role="sub"] { color: #8fb8a2; font-size: 12px; }
QLabel[role="big"] { font-size: 16px; font-weight: 600; color: #ffffff; }
QPushButton { background: #0f2a1f; color: #d8f5e4; border: 1px solid #1f6b47; border-radius: 6px; padding: 8px 12px; }
QPushButton:hover { background: #14402d; border-color: #3dff9a; }
QPushButton:disabled { color: #4d6b5c; border-color: #17382a; }
QPushButton[cell="true"] { font-size: 34px; font-weight: 700; min-width: 84px; min-height: 84px; padding: 0; }
QPushButton[card="true"] { font-size: 26px; min-width: 64px; min-height: 64px; padding: 0; }
QPushButton[pick="true"] { font-size: 15px; min-width: 110px; min-height: 64px; }
QComboBox { background: #0f2a1f; color: #d8f5e4; border: 1px solid #1f6b47; border-radius: 6px; padding: 6px; }
QComboBox QAbstractItemView { background: #0f2a1f; color: #d8f5e4; selection-background-color: #14402d; }
QFrame#Banner { background: #10361f; border: 1px solid #3dff9a; border-radius: 8px; }
"""

_INVITE_WAIT_S = 75


def _label(text: str = "", role: str = "", wrap: bool = True, center: bool = False) -> QLabel:
    lab = QLabel(text)
    if role:
        lab.setProperty("role", role)
    lab.setWordWrap(wrap)
    if center:
        lab.setAlignment(Qt.AlignCenter)
    return lab


class _SnakeView(QWidget):
    CELL = 22

    def __init__(self, game: G.Snake, parent=None):
        super().__init__(parent)
        self.game = game
        self.setFocusPolicy(Qt.StrongFocus)
        self.setFixedSize(game.cols * self.CELL, game.rows * self.CELL)

    def paintEvent(self, _event):
        p = QPainter(self)
        c = self.CELL
        p.fillRect(self.rect(), QColor("#04100b"))
        if self.game.food:
            fx, fy = self.game.food
            p.setBrush(QColor("#ff5d73"))
            p.setPen(Qt.NoPen)
            p.drawEllipse(QRectF(fx * c + 3, fy * c + 3, c - 6, c - 6))
        for i, (x, y) in enumerate(self.game.body):
            p.setBrush(QColor("#3dff9a") if i == 0 else QColor("#1fb36f"))
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(QRectF(x * c + 1, y * c + 1, c - 2, c - 2), 4, 4)
        p.setPen(QColor("#1f6b47"))
        p.setBrush(Qt.NoBrush)
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))

    def keyPressEvent(self, event):
        names = {Qt.Key_Up: "up", Qt.Key_W: "up", Qt.Key_Down: "down", Qt.Key_S: "down",
                 Qt.Key_Left: "left", Qt.Key_A: "left", Qt.Key_Right: "right", Qt.Key_D: "right"}
        name = names.get(event.key())
        if name:
            self.game.turn(name)
        else:
            super().keyPressEvent(event)


class GamesDialog(QDialog):
    active_changed = Signal(bool)        # a friend game is running: the main window checks for moves more often
    _net_error = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("EV Games")
        self.setStyleSheet(_QSS)
        self.setMinimumSize(520, 560)
        self.resize(560, 640)
        self.match: dict | None = None          # {"g", "id", "fid", "name", "state": "waiting"|"playing", "since"}
        self.invite: dict | None = None         # an invitation from a friend that has not been answered yet
        self._snake_timer = QTimer(self)
        self._snake_timer.timeout.connect(self._snake_tick)
        self._net_error.connect(lambda m: self._say(m))

        outer = QVBoxLayout(self)
        outer.setContentsMargins(22, 18, 22, 18)
        outer.setSpacing(10)
        self.banner = QFrame()
        self.banner.setObjectName("Banner")
        bl = QHBoxLayout(self.banner)
        self.banner_text = _label("", "big")
        bl.addWidget(self.banner_text, 1)
        yes = QPushButton("Play")
        yes.clicked.connect(self._accept_invite)
        no = QPushButton("No thanks")
        no.clicked.connect(self._decline_invite)
        bl.addWidget(yes)
        bl.addWidget(no)
        self.banner.setVisible(False)
        outer.addWidget(self.banner)
        self.status = _label("", "sub")
        self.stack = QStackedWidget()
        outer.addWidget(self.stack, 1)
        outer.addWidget(self.status)
        self.stack.addWidget(self._menu_page())
        self.stack.addWidget(self._ttt_page())
        self.stack.addWidget(self._rps_page())
        self.stack.addWidget(self._snake_page())
        self.stack.addWidget(self._memory_page())
        self._tick = QTimer(self)               # a waiting invitation gives up after a while
        self._tick.timeout.connect(self._check_wait)
        self._tick.start(1000)
        self._refresh_opponents()

    # ------------------------------------------------------------------ helpers
    def _say(self, text: str) -> None:
        self.status.setText(text)

    def _go(self, index: int) -> None:
        self._snake_timer.stop()
        self.stack.setCurrentIndex(index)
        self._say("")

    def _back(self) -> None:
        self._snake_timer.stop()
        if self.match is not None:
            self._end_match(tell=True)
        self._go(0)
        self._refresh_opponents()

    def _friends(self) -> list:
        try:
            from core import friends
            return [f for f in friends.get().friends() if f["state"] == "friend"]
        except Exception:                                          # noqa: BLE001
            return []

    def _refresh_opponents(self) -> None:
        keep = self.opp.currentData()
        self.opp.clear()
        self.opp.addItem("EV (the computer)", "ev")
        for f in self._friends():
            self.opp.addItem(f"{f['name']} (EV friend)", f["id"])
        i = self.opp.findData(keep)
        self.opp.setCurrentIndex(max(i, 0))

    def _send(self, msg: dict) -> None:
        """Sends a move to the friend of the running match, off the GUI thread."""
        if self.match is None:
            return
        fid = self.match["fid"]

        def work():
            try:
                from core import friends
                out = friends.get().send_game(fid, msg)
                if out.get("error"):
                    self._net_error.emit(out["error"])
            except Exception as e:                                 # noqa: BLE001
                self._net_error.emit(f"Couldn't reach your friend ({e}).")
        threading.Thread(target=work, daemon=True).start()

    def _send_to(self, fid: str, msg: dict) -> None:
        def work():
            try:
                from core import friends
                friends.get().send_game(fid, msg)
            except Exception:                                      # noqa: BLE001
                pass
        threading.Thread(target=work, daemon=True).start()

    def _start_match(self, game: str, mid: str, fid: str, name: str, state: str) -> None:
        self.match = {"g": game, "id": mid, "fid": fid, "name": name, "state": state, "since": time.time()}
        self.active_changed.emit(True)

    def _end_match(self, tell: bool = False) -> None:
        m, self.match = self.match, None
        if m is not None and tell:
            self._send_to(m["fid"], {"g": m["g"], "op": "quit", "id": m["id"]})
        self.active_changed.emit(False)

    def _check_wait(self) -> None:
        m = self.match
        if m is not None and m["state"] == "waiting" and time.time() - m["since"] > _INVITE_WAIT_S:
            name = m["name"]
            self._end_match(tell=True)
            self._go(0)
            self._say(f"{name} didn't answer. They need EV AI open to get the invitation.")

    def _clear_invite(self) -> None:
        self.invite = None
        self.banner.setVisible(False)

    def showEvent(self, event):
        self._refresh_opponents()
        super().showEvent(event)

    def closeEvent(self, event):
        self._snake_timer.stop()
        if self.invite is not None:
            self._decline_invite()
        if self.match is not None:
            self._end_match(tell=True)
        super().closeEvent(event)

    def reject(self):
        self._snake_timer.stop()
        if self.invite is not None:
            self._decline_invite()
        if self.match is not None:
            self._end_match(tell=True)
        super().reject()

    # ------------------------------------------------------------------ menu
    def _menu_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(12)
        lay.addWidget(_label("EV GAMES", "title"))
        lay.addWidget(_label("Pick who to play against, then a game. Snake and Memory match are for one player.", "sub"))
        row = QHBoxLayout()
        row.addWidget(_label("Play against"))
        self.opp = QComboBox()
        row.addWidget(self.opp, 1)
        lay.addLayout(row)
        lay.addWidget(_label("Friends show up here once you have added them in FRIENDS. They get an invitation if EV AI is "
                             "running on their PC.", "sub"))
        for text, fn in (("TIC-TAC-TOE", self._open_ttt), ("ROCK  PAPER  SCISSORS", self._open_rps),
                         ("SNAKE", self._open_snake), ("MEMORY MATCH", self._open_memory)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            lay.addWidget(b)
        lay.addWidget(_label("YOUR OWN GAMES", "sub"))
        row2 = QHBoxLayout()
        self.html_combo = QComboBox()
        row2.addWidget(self.html_combo, 1)
        play = QPushButton("Play")
        play.clicked.connect(self._play_html)
        rm = QPushButton("Remove")
        rm.clicked.connect(self._remove_html)
        row2.addWidget(play)
        row2.addWidget(rm)
        lay.addLayout(row2)
        imp = QPushButton("IMPORT A GAME (.html file)")
        imp.clicked.connect(self._import_html)
        lay.addWidget(imp)
        lay.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(self.close)
        lay.addWidget(close)
        self._refresh_html()
        return page

    def _refresh_html(self) -> None:
        self.html_combo.clear()
        try:
            games = G.list_html_games()
        except Exception:                                          # noqa: BLE001
            games = []
        for p in games:
            self.html_combo.addItem(p.stem, str(p))
        if not games:
            self.html_combo.addItem("(none imported yet)", "")

    def _import_html(self) -> None:
        from PySide6.QtWidgets import QFileDialog
        path, _f = QFileDialog.getOpenFileName(self, "Import a game", "", "HTML games (*.html *.htm)")
        if not path:
            return
        dest, why = G.import_html_game(path)
        if dest is None:
            self._say(why)
            return
        self._refresh_html()
        self.html_combo.setCurrentIndex(max(self.html_combo.findData(str(dest)), 0))
        self._say(f"Imported {dest.stem}. Press Play.")

    def _play_html(self) -> None:
        path = self.html_combo.currentData()
        if not path:
            self._say("Import an .html game first.")
            return
        from pathlib import Path
        url = Path(path).as_uri()
        try:                                    # its own app window (no tabs or address bar), like an installed app
            import subprocess
            from tools import photo_sorter
            found = photo_sorter.find_browser()
            if found:
                subprocess.Popen([found[1], f"--app={url}", "--window-size=1100,750"], close_fds=True)
                self._say("Opened as its own app window.")
                return
        except Exception:                                          # noqa: BLE001
            pass
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        self._say("Opened in your browser (Chrome or Edge wasn't found for an app window).")

    def _remove_html(self) -> None:
        path = self.html_combo.currentData()
        if path:
            try:
                from pathlib import Path
                Path(path).unlink()
            except OSError:
                pass
            self._refresh_html()
            self._say("Removed.")

    def _opponent(self) -> tuple:
        data = self.opp.currentData()
        if not data or data == "ev":
            return "ev", "EV"
        return data, self.opp.currentText().replace(" (EV friend)", "")

    def _invite(self, game: str) -> bool:
        """Starts a friend game by sending the invitation. Returns False when playing EV."""
        who, name = self._opponent()
        if who == "ev":
            return False
        mid = secrets.token_hex(4)
        self._start_match(game, mid, who, name, "waiting")
        self._send({"g": game, "op": "invite", "id": mid})
        self._say(f"Waiting for {name} to accept… (they need EV AI open)")
        return True

    # ------------------------------------------------------------------ tic-tac-toe
    def _ttt_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.addWidget(_label("TIC-TAC-TOE", "title"))
        self.ttt_info = _label("", "big", center=True)
        lay.addWidget(self.ttt_info)
        grid = QGridLayout()
        grid.setSpacing(6)
        grid.setContentsMargins(0, 0, 0, 0)
        self.ttt_cells = []
        for i in range(9):
            b = QPushButton("")
            b.setProperty("cell", True)
            b.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            b.setFixedSize(88, 88)                         # every square exactly the same size, whatever is written in it
            b.setStyleSheet("QPushButton { padding: 0px; margin: 0px; font-size: 38px; font-weight: 700; }")
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda _c=False, i=i: self._ttt_click(i))
            grid.addWidget(b, i // 3, i % 3, Qt.AlignCenter)
            self.ttt_cells.append(b)
        holder = QHBoxLayout()
        holder.addStretch(1)
        holder.addLayout(grid)
        holder.addStretch(1)
        lay.addLayout(holder)
        row = QHBoxLayout()
        self.ttt_again = QPushButton("Play again")
        self.ttt_again.clicked.connect(self._ttt_again)
        back = QPushButton("Back to games")
        back.clicked.connect(self._back)
        row.addWidget(self.ttt_again)
        row.addWidget(back)
        lay.addLayout(row)
        lay.addStretch(1)
        return page

    def _open_ttt(self) -> None:
        if self._invite("ttt"):
            self.ttt_online = True
            self._ttt_reset("X")
            self.ttt_info.setText(f"Waiting for {self.match['name']}…")
            self._ttt_enable(False)
        else:
            self.ttt_online = False
            self._ttt_reset("X")
        self._go(1)
        if self.match is not None:
            self._say(f"Waiting for {self.match['name']} to accept… (they need EV AI open)")

    def _ttt_reset(self, mine: str) -> None:
        self.ttt_board = [""] * 9
        self.ttt_mine = mine
        self.ttt_turn = "X"
        self.ttt_over = False
        for b in self.ttt_cells:
            b.setText("")
        self.ttt_again.setVisible(False)
        self._ttt_show()

    def _ttt_enable(self, on: bool) -> None:
        for i, b in enumerate(self.ttt_cells):
            b.setEnabled(on and not self.ttt_board[i] and not self.ttt_over)

    def _ttt_name(self) -> str:
        return self.match["name"] if (self.ttt_online and self.match) else "EV"

    def _ttt_show(self) -> None:
        for i, b in enumerate(self.ttt_cells):
            b.setText(self.ttt_board[i])
        w = G.ttt_winner(self.ttt_board)
        if w:
            self.ttt_over = True
            self.ttt_info.setText("It's a draw." if w == "draw" else ("You win! 🎉" if w == self.ttt_mine else f"{self._ttt_name()} wins."))
            # Online, only the player who was O may start the next game (they go first), so both never swap at once.
            starter = (not self.ttt_online) or (self.match is not None and self.ttt_mine == "O")
            self.ttt_again.setVisible(starter)
            if self.ttt_online and not starter and self.match is not None:
                self.ttt_info.setText(self.ttt_info.text() + f"\nWaiting for {self.match['name']} to start the next game.")
        else:
            mine = self.ttt_turn == self.ttt_mine
            self.ttt_info.setText(f"Your turn ({self.ttt_mine})" if mine else f"{self._ttt_name()} is thinking…"
                                  if not self.ttt_online else f"Waiting for {self._ttt_name()}…")
        self._ttt_enable(self.ttt_turn == self.ttt_mine)

    def _ttt_click(self, i: int) -> None:
        if self.ttt_over or self.ttt_turn != self.ttt_mine or self.ttt_board[i]:
            return
        self._ttt_play(i, self.ttt_mine)
        if self.ttt_online:
            self._send({"g": "ttt", "op": "move", "id": self.match["id"], "cell": i})
        elif not self.ttt_over:
            QTimer.singleShot(450, self._ttt_ev_move)

    def _ttt_play(self, i: int, who: str) -> None:
        self.ttt_board[i] = who
        self.ttt_turn = "O" if who == "X" else "X"
        self._ttt_show()

    def _ttt_ev_move(self) -> None:
        if self.ttt_over or self.ttt_online or self.stack.currentIndex() != 1:
            return
        ev = "O" if self.ttt_mine == "X" else "X"
        if self.ttt_turn == ev:
            i = G.ttt_ai(self.ttt_board, ev, "hard")
            if i >= 0:
                self._ttt_play(i, ev)

    def _ttt_again(self) -> None:
        if self.ttt_online:
            if self.match is None:
                return
            # The one who was O last time goes first: swap sides by asking for a fresh game.
            mine = "O" if self.ttt_mine == "X" else "X"
            self._ttt_reset(mine)
            self._send({"g": "ttt", "op": "accept", "id": self.match["id"]})       # "accept" again = new game, sides swapped
        else:
            mine = "O" if self.ttt_mine == "X" else "X"
            self._ttt_reset(mine)
            if mine == "O":
                QTimer.singleShot(450, self._ttt_ev_move)

    # ------------------------------------------------------------------ rock paper scissors
    def _rps_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.addWidget(_label("ROCK  PAPER  SCISSORS", "title"))
        self.rps_info = _label("Pick one.", "big", center=True)
        lay.addWidget(self.rps_info)
        row = QHBoxLayout()
        self.rps_btns = {}
        for key, text in (("r", "✊ Rock"), ("p", "✋ Paper"), ("s", "✌ Scissors")):
            b = QPushButton(text)
            b.setProperty("pick", True)
            b.clicked.connect(lambda _c=False, k=key: self._rps_pick(k))
            row.addWidget(b)
            self.rps_btns[key] = b
        lay.addLayout(row)
        self.rps_score = _label("", "sub", center=True)
        lay.addWidget(self.rps_score)
        back = QPushButton("Back to games")
        back.clicked.connect(self._back)
        lay.addWidget(back)
        lay.addStretch(1)
        return page

    def _open_rps(self) -> None:
        self.rps_online = self._invite("rps")
        self.rps_mine_q: list = []
        self.rps_theirs_q: list = []
        self.rps_wins = self.rps_losses = self.rps_draws = 0
        self._rps_score()
        self._rps_enable(not self.rps_online)
        self.rps_info.setText(f"Waiting for {self.match['name']}…" if self.rps_online else "Pick one.")
        self._go(2)
        if self.match is not None:
            self._say(f"Waiting for {self.match['name']} to accept… (they need EV AI open)")

    def _rps_enable(self, on: bool) -> None:
        for b in self.rps_btns.values():
            b.setEnabled(on)

    def _rps_score(self) -> None:
        self.rps_score.setText(f"You {self.rps_wins}   ·   Draws {self.rps_draws}   ·   Them {self.rps_losses}")

    def _rps_pick(self, key: str) -> None:
        if not self.rps_online:
            theirs = G.rps_ai()
            self._rps_resolve(key, theirs, "EV")
            return
        if self.match is None or self.match["state"] != "playing":
            return
        self.rps_mine_q.append(key)
        self._send({"g": "rps", "op": "pick", "id": self.match["id"], "pick": key})
        self._rps_enable(False)
        self.rps_info.setText(f"You chose {G.RPS_NAMES[key]}. Waiting for {self.match['name']}…")
        self._rps_try()

    def _rps_try(self) -> None:
        while self.rps_mine_q and self.rps_theirs_q:
            self._rps_resolve(self.rps_mine_q.pop(0), self.rps_theirs_q.pop(0), self.match["name"] if self.match else "Them")

    def _rps_resolve(self, mine: str, theirs: str, name: str) -> None:
        res = G.rps_result(mine, theirs)
        if res == "win":
            self.rps_wins += 1
        elif res == "lose":
            self.rps_losses += 1
        else:
            self.rps_draws += 1
        verdict = {"win": "You win this round! 🎉", "lose": f"{name} wins this round.", "draw": "Draw."}[res]
        self.rps_info.setText(f"You: {G.RPS_NAMES[mine]}   {name}: {G.RPS_NAMES[theirs]}\n{verdict}")
        self._rps_score()
        self._rps_enable(True)

    # ------------------------------------------------------------------ snake
    def _snake_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.addWidget(_label("SNAKE", "title"))
        self.snake_info = _label("Arrow keys or W A S D. Eat the red dots.", "sub")
        lay.addWidget(self.snake_info)
        self.snake_holder = QHBoxLayout()
        self.snake_holder.addStretch(1)
        self.snake_view = _SnakeView(G.Snake())
        self.snake_holder.addWidget(self.snake_view)
        self.snake_holder.addStretch(1)
        lay.addLayout(self.snake_holder)
        row = QHBoxLayout()
        again = QPushButton("New game")
        again.clicked.connect(self._open_snake)
        back = QPushButton("Back to games")
        back.clicked.connect(self._back)
        row.addWidget(again)
        row.addWidget(back)
        lay.addLayout(row)
        lay.addStretch(1)
        self.snake_best = 0
        return page

    def _open_snake(self) -> None:
        self.snake_view.game = G.Snake()
        self._go(3)
        self.snake_info.setText("Arrow keys or W A S D. Eat the red dots.   Score 0")
        self._snake_timer.start(115)
        self.snake_view.setFocus()
        self.snake_view.update()

    def _snake_tick(self) -> None:
        g = self.snake_view.game
        g.step()
        self.snake_view.update()
        self.snake_best = max(self.snake_best, g.score)
        if g.alive:
            self.snake_info.setText(f"Score {g.score}   ·   Best this time {self.snake_best}")
        else:
            self._snake_timer.stop()
            self.snake_info.setText(f"Game over. Score {g.score}   ·   Best this time {self.snake_best}. Press New game.")

    # ------------------------------------------------------------------ memory match
    def _memory_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.addWidget(_label("MEMORY MATCH", "title"))
        self.mem_info = _label("", "big", center=True)
        lay.addWidget(self.mem_info)
        grid = QGridLayout()
        grid.setSpacing(6)
        self.mem_btns = []
        for i in range(16):
            b = QPushButton("?")
            b.setProperty("card", True)
            b.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            b.clicked.connect(lambda _c=False, i=i: self._mem_click(i))
            grid.addWidget(b, i // 4, i % 4)
            self.mem_btns.append(b)
        holder = QHBoxLayout()
        holder.addStretch(1)
        holder.addLayout(grid)
        holder.addStretch(1)
        lay.addLayout(holder)
        row = QHBoxLayout()
        again = QPushButton("New game")
        again.clicked.connect(self._open_memory)
        back = QPushButton("Back to games")
        back.clicked.connect(self._back)
        row.addWidget(again)
        row.addWidget(back)
        lay.addLayout(row)
        lay.addStretch(1)
        return page

    def _open_memory(self) -> None:
        self.mem_deck = G.memory_deck(8)
        self.mem_up: list = []
        self.mem_done: set = set()
        self.mem_moves = 0
        self.mem_lock = False
        for b in self.mem_btns:
            b.setText("?")
            b.setEnabled(True)
        self.mem_info.setText("Find the matching pairs. Moves: 0")
        self._go(4)

    def _mem_click(self, i: int) -> None:
        if self.mem_lock or i in self.mem_up or i in self.mem_done:
            return
        self.mem_btns[i].setText(self.mem_deck[i])
        self.mem_up.append(i)
        if len(self.mem_up) < 2:
            return
        self.mem_moves += 1
        a, b = self.mem_up
        if self.mem_deck[a] == self.mem_deck[b]:
            self.mem_done.update((a, b))
            self.mem_btns[a].setEnabled(False)
            self.mem_btns[b].setEnabled(False)
            self.mem_up = []
            self.mem_info.setText(f"Found them all in {self.mem_moves} moves! 🎉" if len(self.mem_done) == 16
                                  else f"Match! Moves: {self.mem_moves}")
        else:
            self.mem_lock = True
            self.mem_info.setText(f"No match. Moves: {self.mem_moves}")
            QTimer.singleShot(750, self._mem_hide)

    def _mem_hide(self) -> None:
        for i in self.mem_up:
            if i not in self.mem_done:
                self.mem_btns[i].setText("?")
        self.mem_up = []
        self.mem_lock = False

    # ------------------------------------------------------------------ friend messages
    def on_game_event(self, ev: dict) -> None:
        """A move or invitation from a friend (called by the main window for every 'game' event)."""
        g = ev["game"]
        fid, name = ev["fid"], ev["name"]
        op, mid, game = g["op"], g["id"], g["g"]
        if op == "invite":
            if self.match is not None or self.invite is not None:
                self._send_to(fid, {"g": game, "op": "decline", "id": mid})        # busy
                return
            self.invite = {"g": game, "id": mid, "fid": fid, "name": name, "at": time.time()}
            self.banner_text.setText(f"{name} wants to play {G.GAME_TITLES[game]}.")
            self.banner.setVisible(True)
            return
        if op in ("quit", "decline") and self.invite and self.invite["id"] == mid and self.invite["fid"] == fid:
            self._clear_invite()                                    # the inviter gave up before we answered
            return
        m = self.match
        if m is None or m["id"] != mid or m["fid"] != fid or m["g"] != game:
            return
        if op == "decline":
            self._end_match()
            self._go(0)
            self._say(f"{name} said no thanks.")
        elif op == "quit":
            self._end_match()
            self._go(0)
            self._say(f"{name} left the game.")
        elif op == "accept":
            if m["state"] == "waiting":                                   # they took our invitation: we are X / first
                m["state"] = "playing"
                self._say(f"Playing {name}.")
                if game == "ttt":
                    self._ttt_reset("X")
                else:
                    self._rps_enable(True)
                    self.rps_info.setText("Pick one.")
            elif game == "ttt" and self.ttt_over and self.ttt_mine == "X":   # rematch: only O may ask, and only when done
                mine = "O" if self.ttt_mine == "X" else "X"
                self._ttt_reset(mine)
        elif op == "move" and game == "ttt" and m["state"] == "playing":
            cell = g["cell"]
            theirs = "O" if self.ttt_mine == "X" else "X"
            if not self.ttt_over and self.ttt_turn == theirs and not self.ttt_board[cell]:
                self._ttt_play(cell, theirs)
        elif op == "pick" and game == "rps" and m["state"] == "playing":
            if len(self.rps_theirs_q) < 3:
                self.rps_theirs_q.append(g["pick"])
                self._rps_try()

    def _accept_invite(self) -> None:
        inv, self.invite = self.invite, None
        self.banner.setVisible(False)
        if inv is None:
            return
        if self.match is not None or time.time() - inv.get("at", 0) > _INVITE_WAIT_S - 5:
            self._send_to(inv["fid"], {"g": inv["g"], "op": "decline", "id": inv["id"]})     # busy, or too old to still be waiting
            self._say("That invitation has expired." if self.match is None else "Finish your current game first.")
            return
        self._start_match(inv["g"], inv["id"], inv["fid"], inv["name"], "playing")
        self._send({"g": inv["g"], "op": "accept", "id": inv["id"]})
        if inv["g"] == "ttt":
            self.ttt_online = True
            self._ttt_reset("O")                  # the one who invited moves first
            self._go(1)
        else:
            self.rps_online = True
            self.rps_mine_q, self.rps_theirs_q = [], []
            self.rps_wins = self.rps_losses = self.rps_draws = 0
            self._rps_score()
            self._rps_enable(True)
            self.rps_info.setText("Pick one.")
            self._go(2)
        self._say(f"Playing {inv['name']}.")

    def _decline_invite(self) -> None:
        inv, self.invite = self.invite, None
        self.banner.setVisible(False)
        if inv is not None:
            self._send_to(inv["fid"], {"g": inv["g"], "op": "decline", "id": inv["id"]})
