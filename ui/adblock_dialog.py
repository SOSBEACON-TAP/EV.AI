"""
ui/adblock_dialog.py
----------------------
SYSTEM AD BLOCKER: block known ad and tracker servers for every program on this computer through the Windows hosts file.
Chrome has its own switch in the EV extension. See core/hosts_blocker.py for exactly what it does and does not do.
"""
from __future__ import annotations

import threading

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout

from core import hosts_blocker, user_prefs
from ui.theme import dialog_stylesheet
from ui.wrapcheck import WrapCheckBox


class AdBlockDialog(QDialog):
    _finished = Signal(bool, str)           # worker thread -> window (a plain QTimer from a thread never fires)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("System ad blocker")
        self.setMinimumWidth(520)
        self.setStyleSheet(dialog_stylesheet(user_prefs.get("theme")))
        lay = QVBoxLayout(self)
        head = QLabel("SYSTEM AD BLOCKER  (all programs)")
        head.setObjectName("SectionTitle")
        lay.addWidget(head)
        self.state = QLabel("")
        lay.addWidget(self.state)
        info = QLabel(
            f"Blocks about {hosts_blocker.count()} well-known ad and tracker servers for every program on this computer, by adding one "
            "marked section to the Windows hosts file. Windows will ask for permission (the normal administrator question) each time "
            "you turn it on or off. Turning it off removes exactly that section, and a backup of your original file is kept.\n\n"
            "What it cannot do: it cannot remove ads that a program streams from its own servers. Spotify's audio ads are one "
            "example, because they come from the same servers as the music. Spotify Premium is the way to remove them; EV does not "
            "change other companies' programs. For Chrome, use the Block ads switch in the EV extension.")
        info.setWordWrap(True)
        lay.addWidget(info)
        row = QHBoxLayout()
        self.on = QPushButton("TURN ON")
        self.off = QPushButton("TURN OFF")
        self.on.clicked.connect(lambda: self._set(True))
        self.off.clicked.connect(lambda: self._set(False))
        close = QPushButton("CLOSE")
        close.clicked.connect(self.accept)
        for b in (self.on, self.off, close):
            row.addWidget(b)
        lay.addLayout(row)
        self.note = QLabel("")
        self.note.setWordWrap(True)
        lay.addWidget(self.note)

        spot = QLabel("SPOTIFY")
        spot.setObjectName("SectionTitle")
        lay.addWidget(spot)
        spot_info = QLabel(
            "The system ad blocker cannot remove ads that Spotify plays inside its own audio stream, and EV AI will not "
            "tamper with Spotify. What EV can do instead: when Spotify says an ad is playing, mute only Spotify's own "
            "volume (never the whole computer) and bring it back when the music returns. The ad still plays, you just "
            "do not hear it. If you muted Spotify yourself, EV leaves it alone. For Spotify in Chrome (open.spotify.com) the EV extension "
            "does the same for the tab, whenever its Block ads switch is on.")
        spot_info.setWordWrap(True)
        lay.addWidget(spot_info)
        self.spotify = WrapCheckBox("Mute Spotify while an ad plays")
        self.spotify.setChecked(bool(user_prefs.get("spotify_ad_mute")))
        self.spotify.toggled.connect(self._spotify_toggled)
        lay.addWidget(self.spotify)
        chk = QPushButton("CHECK SPOTIFY NOW")
        chk.clicked.connect(self._check_spotify)
        lay.addWidget(chk)
        self._finished.connect(self._after_set)
        self._refresh()

    def _spotify_toggled(self, on: bool) -> None:
        """Saves the choice AND starts or stops the watcher right now (it used to start only at the next launch)."""
        user_prefs.set_value("spotify_ad_mute", bool(on))
        try:
            from core import spotify_mute
            if on:
                if not spotify_mute.start():
                    QMessageBox.warning(self, "Spotify mute", "Could not start the Spotify watcher on this computer "
                                        "(needs Windows and the audio parts, pycaw and comtypes).")
            else:
                spotify_mute.stop()
        except Exception as e:
            QMessageBox.warning(self, "Spotify mute", f"Could not change it: {e}")

    def _check_spotify(self) -> None:
        """Shows what EV sees in Spotify's windows and audio right now (play an ad first, then press this)."""
        try:
            from core import spotify_mute
            QMessageBox.information(self, "Spotify check", spotify_mute.diagnose())
        except Exception as e:
            QMessageBox.warning(self, "Spotify check", f"Could not check: {e}")

    def _refresh(self) -> None:
        on = hosts_blocker.is_on()
        self.state.setText(("●  ON" if on else "○  OFF") + "  -  system ad blocker")
        self.state.setStyleSheet("color:#7BE0A0;" if on else "")
        self.on.setEnabled(not on)
        self.off.setEnabled(on)

    def _set(self, on: bool) -> None:
        self.on.setEnabled(False)
        self.off.setEnabled(False)
        self.note.setText("Waiting for Windows permission…")

        def work():
            try:
                ok, msg = hosts_blocker.set_enabled(on)
            except Exception as e:
                ok, msg = False, f"Could not change it: {e}"
            self._finished.emit(bool(ok), str(msg))

        threading.Thread(target=work, daemon=True).start()

    def _after_set(self, ok: bool, msg: str) -> None:
        self.note.setText(msg)
        self._refresh()
