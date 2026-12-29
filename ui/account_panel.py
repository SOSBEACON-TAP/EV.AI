"""
ui/account_panel.py
-------------------
Settings > Your EV account: the profile, photo, password, recovery codes, cloud backup, a copy of your data and account
deletion, for whoever is signed in. The screens hold no account logic: core/account_flow.py does the work (off the screen
thread) and says what happened in plain words.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QInputDialog, QLineEdit, QMessageBox,
    QScrollArea, QVBoxLayout, QWidget,
)

from core import account_flow, personalise
from core import profile_options as po
from ui import onboarding_widgets as W
from ui.onboarding_steps import STAY_CHOICES

_CLOUD_TEXT = {
    "linked": "Cloud backup is on. Your profile and settings are saved, encrypted with your password.",
    "off": "Cloud backup is off. Nothing from this account is uploaded.",
    "pending": "Cloud backup is waiting: EV couldn't reach the cloud when you signed up. Turn it on again to finish the link.",
    "relink": "The cloud backup needs fixing: its password no longer matches your EV password.",
}


def show_codes(parent, codes, email: str = "") -> None:
    """Shows recovery codes once, with Copy and Save."""
    dlg = QDialog(parent)
    dlg.setWindowTitle("Your recovery codes")
    dlg.setStyleSheet("QDialog { background: #0a1626; }" + W.QSS)
    lay = QVBoxLayout(dlg)
    lay.setContentsMargins(26, 22, 26, 22)
    lay.setSpacing(12)
    lay.addWidget(W.make_label("Your recovery codes", "h1"))
    lay.addWidget(W.make_label("Each code works once if you forget your password. Keep them somewhere safe. They are shown "
                               "only now, and any older codes no longer work.", "sub"))
    grid = QGridLayout()
    for i, code in enumerate(codes):
        cell = W.make_label(code, "code", wrap=False)
        cell.setAlignment(Qt.AlignCenter)
        cell.setTextInteractionFlags(Qt.TextSelectableByMouse)
        grid.addWidget(cell, i // 2, i % 2)
    lay.addLayout(grid)
    text = ("EV AI recovery codes" + (f" for {email}" if email else "") +
            "\nEach code can be used once to reset your password.\n\n" + "\n".join(codes) + "\n")
    note = W.make_label("", "ok")
    note.setVisible(False)

    def copy() -> None:
        QApplication.clipboard().setText(text)
        note.setText("Copied.")
        note.setVisible(True)

    def save() -> None:
        path, _f = QFileDialog.getSaveFileName(dlg, "Save recovery codes", str(Path.home() / "EV-AI-recovery-codes.txt"),
                                               "Text files (*.txt)")
        if not path:
            return
        try:
            Path(path).write_text(text, encoding="utf-8")
            note.setText("Saved.")
        except OSError as e:
            note.setText(f"Couldn't save ({e}).")
        note.setVisible(True)
    row = QHBoxLayout()
    row.addWidget(W.make_button("Copy all", "", copy))
    row.addWidget(W.make_button("Save as a file…", "", save))
    row.addStretch(1)
    row.addWidget(W.make_button("Done", "primary", dlg.accept))
    lay.addWidget(note)
    lay.addLayout(row)
    dlg.exec()


class EVAccountDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Your EV account")
        avail = None
        try:
            from PySide6.QtGui import QGuiApplication
            scr = QGuiApplication.primaryScreen()
            avail = scr.availableGeometry() if scr is not None else None
        except Exception:                                          # noqa: BLE001
            pass
        w, h = 720, 760
        if avail is not None:                                      # never bigger than the screen
            w, h = min(w, avail.width() - 60), min(h, avail.height() - 80)
        self.setMinimumSize(min(560, w), min(520, h))
        self.resize(w, h)
        self.setStyleSheet("QDialog { background: #0a1626; }" + W.QSS)
        self.flow = account_flow.current()
        self.jobs = W.Jobs(self)
        self._busy: list = []
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        holder = QWidget()
        scroll.setWidget(holder)
        self.col = QVBoxLayout(holder)
        self.col.setContentsMargins(28, 24, 28, 24)
        self.col.setSpacing(16)
        outer.addWidget(scroll)
        if self.flow is None or self.flow.account is None:
            self._guest()
        else:
            self._build()
        try:
            from ui.fitwidth import fit
            fit(holder, gentle=True)
            holder.setMinimumWidth(0)
        except Exception:                                          # noqa: BLE001
            pass

    # ------------------------------------------------------------------ helpers
    def _card(self, title: str, note: str = ""):
        frame = QFrame()
        frame.setObjectName("card")
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(10)
        lay.addWidget(W.make_label(title, "h2"))
        if note:
            lay.addWidget(W.make_label(note, "hint"))
        self.col.addWidget(frame)
        return lay

    def _status(self, lay):
        label = W.make_label("", "ok")
        label.setVisible(False)
        lay.addWidget(label)
        return label

    @staticmethod
    def _say(label, text: str, ok: bool = True) -> None:
        label.setProperty("role", "ok" if ok else "err")
        W.repolish(label)
        label.setText(text or "")
        label.setVisible(bool(text))

    def _run(self, fn, callback, buttons=(), status=None, working: str = "") -> None:
        for b in buttons:
            b.setEnabled(False)
        if status is not None and working:
            self._say(status, working)

        def back(out) -> None:
            for b in buttons:
                b.setEnabled(True)
            if isinstance(out, BaseException):
                if status is not None:
                    self._say(status, "Something went wrong (" + (str(out) or type(out).__name__) + ").", False)
                return
            callback(out)
        self.jobs.run(fn, back)

    def _ask_password(self, why: str) -> str | None:
        text, ok = QInputDialog.getText(self, "Your password", why, QLineEdit.Password)
        return text if ok else None

    @property
    def acct(self):
        return self.flow.account

    # ------------------------------------------------------------------ guest
    def _guest(self) -> None:
        self.col.addWidget(W.make_label("You're not signed in", "h1"))
        self.col.addWidget(W.make_label("EV started without signing in, so settings and data are shared on this PC. Sign in or "
                                        "create an account to keep them separate and backed up.", "sub"))
        self.col.addWidget(W.make_button("Sign in or create an account", "primary", self._restart_to_sign_in))
        self._keys_card()
        self.col.addStretch(1)

    def _restart_to_sign_in(self) -> None:
        from ui.accounts_dialog import _restart_app
        self.accept()
        _restart_app()

    # ------------------------------------------------------------------ signed in
    def _build(self) -> None:
        self._header()
        self._profile_card()
        self._security_card()
        self._cloud_card()
        self._data_card()
        self._keys_card()
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(W.make_button("Sign out", "", self._sign_out))
        row.addWidget(W.make_button("Close", "primary", self.accept))
        self.col.addLayout(row)

    def _keys_card(self) -> None:
        lay = self._card("API keys, email & voice",
                         "Change the AI provider and its API key, the email (Outlook) account and the voice. "
                         "Keys stay on this PC and are never uploaded.")
        lay.addWidget(W.make_button("Open API keys & email…", "", self._open_keys))

    def _open_keys(self) -> None:
        from ui.accounts_dialog import AccountsDialog
        AccountsDialog(self).exec()

    def _header(self) -> None:
        a = self.acct
        row = QHBoxLayout()
        row.setSpacing(16)
        self.avatar = W.Avatar(76)
        self._load_avatar()
        row.addWidget(self.avatar)
        text = QVBoxLayout()
        text.setSpacing(2)
        self.h_name = W.make_label(a.full_name, "h1", wrap=False)
        self.h_mail = W.make_label(a.email, "sub", wrap=False)
        self.h_badges = W.make_label("", "hint", wrap=False)
        text.addWidget(self.h_name)
        text.addWidget(self.h_mail)
        text.addWidget(self.h_badges)
        row.addLayout(text, 1)
        self.col.addLayout(row)
        self._badges()

    def _badges(self) -> None:
        a = self.acct
        bits = ["Owner of this PC" if a.is_owner else "Member", "Google linked" if a.google_linked else "",
                {"linked": "Cloud backup on", "off": "Cloud backup off", "pending": "Cloud backup waiting",
                 "relink": "Cloud backup needs fixing"}.get(a.cloud_state, "")]
        self.h_badges.setText("  ·  ".join(b for b in bits if b))
        self.h_name.setText(a.full_name)

    def _load_avatar(self) -> None:
        a = self.acct
        self.avatar.set_initials(a.full_name)
        if a.avatar and a.avatar_file.is_file():
            from PySide6.QtGui import QImage
            image = QImage(str(a.avatar_file))
            if not image.isNull():
                self.avatar.set_image(image)

    # -- profile
    def _profile_card(self) -> None:
        a = self.acct
        p = a.profile
        lay = self._card("Profile")
        self.f_name = QLineEdit(a.full_name)
        self.f_name.setMaxLength(po.NAME_MAX)
        self.f_nick = QLineEdit(str(p.get("nickname") or ""))
        self.f_nick.setMaxLength(po.NICKNAME_MAX)
        self.f_age = W.make_combo([("Choose…", "")] + [(x, x) for x in po.AGE_RANGES], p.get("age_range") or "")
        self.f_country = W.make_combo([("Choose…", "")] + [(c, c) for c in po.COUNTRIES], p.get("country") or "")
        self.f_lang = W.make_combo([(n, c) for c, n, _v in po.LANGUAGES], p.get("language") or "en")
        self.f_tz = W.make_combo([(po.tz_label(i), i) for i, _c, _o in po.TIMEZONES], p.get("timezone") or po.local_timezone())
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)
        for i, (cap, widget) in enumerate((("Full name", self.f_name), ("Nickname", self.f_nick), ("Age range", self.f_age),
                                           ("Country", self.f_country), ("Language", self.f_lang), ("Time zone", self.f_tz))):
            grid.addWidget(W.Field(cap, widget), i // 2, i % 2)
        lay.addLayout(grid)
        self.body_on = W.Switch("Let EV use my height and weight (health and fitness answers)")
        self.body_on.setChecked(bool(a.consent.get("body_data")))
        self.f_h = QLineEdit(f"{p['height_cm']:g}" if p.get("height_cm") else "")
        self.f_h.setPlaceholderText("cm")
        self.f_w = QLineEdit(f"{p['weight_kg']:g}" if p.get("weight_kg") else "")
        self.f_w.setPlaceholderText("kg")
        self.body_on.toggled.connect(lambda on: (self.f_h.setEnabled(on), self.f_w.setEnabled(on)))
        self.f_h.setEnabled(self.body_on.isChecked())
        self.f_w.setEnabled(self.body_on.isChecked())
        lay.addWidget(self.body_on)
        hw = QHBoxLayout()
        hw.addWidget(W.Field("Height (cm)", self.f_h))
        hw.addWidget(W.Field("Weight (kg)", self.f_w))
        lay.addLayout(hw)
        lay.addWidget(W.make_label("Turning this off removes your height and weight from EV.", "hint"))
        self.profile_msg = self._status(lay)
        row = QHBoxLayout()
        self.photo_btn = W.make_button("Change photo…", "", self._photo)
        self.save_btn = W.make_button("Save profile", "primary", self._save_profile)
        row.addWidget(self.photo_btn)
        row.addStretch(1)
        row.addWidget(self.save_btn)
        lay.addLayout(row)

    def _photo(self) -> None:
        path, _f = QFileDialog.getOpenFileName(self, "Choose a profile picture", "", "Pictures (*.png *.jpg *.jpeg *.bmp *.webp)")
        if not path:
            return
        png, image = W.square_png(path)
        if png is None:
            self._say(self.profile_msg, str(image), False)
            return
        self._run(lambda: self.flow.save_avatar(png), lambda res: self._photo_done(res, image),
                  (self.photo_btn,), self.profile_msg, "Saving…")

    def _photo_done(self, res, image) -> None:
        if res.ok:
            self.avatar.set_image(image)
        self._say(self.profile_msg, "Photo saved." if res.ok else res.message, res.ok)

    def _save_profile(self) -> None:
        profile = {"nickname": " ".join(self.f_nick.text().split()), "age_range": self.f_age.currentData() or "",
                   "country": self.f_country.currentData() or "", "language": self.f_lang.currentData() or "en",
                   "timezone": self.f_tz.currentData() or ""}
        consent = {"body_data": self.body_on.isChecked()}
        if self.body_on.isChecked():
            h, w = W.parse_number(self.f_h.text()), W.parse_number(self.f_w.text())
            (hlo, hhi), (wlo, whi) = po.HEIGHT_CM, po.WEIGHT_KG
            if (self.f_h.text().strip() and (h is None or not hlo <= h <= hhi)) or \
                    (self.f_w.text().strip() and (w is None or not wlo <= w <= whi)):
                self._say(self.profile_msg, f"Height should be {hlo}–{hhi} cm and weight {wlo}–{whi} kg.", False)
                return
            if h is not None:
                profile["height_cm"] = h
            if w is not None:
                profile["weight_kg"] = w
        name = self.f_name.text()
        self._run(lambda: self.flow.save_profile(full_name=name, profile=profile, consent=consent), self._saved,
                  (self.save_btn,), self.profile_msg, "Saving…")

    def _saved(self, res) -> None:
        if res.ok:
            self._badges()
            self.h_mail.setText(self.acct.email)
            self.avatar.set_initials(self.acct.full_name)
            self._load_avatar()
        self._say(self.profile_msg, "Saved." if res.ok else res.message, res.ok)

    # -- sign-in and security
    def _security_card(self) -> None:
        a = self.acct
        lay = self._card("Sign-in and security")
        self.stay = W.make_combo(STAY_CHOICES, a.stay_signed_in if a.stay_signed_in in {k for k, _l in STAY_CHOICES} else "7")
        lay.addWidget(W.Field("Staying signed in", self.stay))
        self.stay_btn = W.make_button("Save", "", self._save_stay)
        lay.addWidget(self.stay_btn, 0, Qt.AlignLeft)
        lay.addWidget(W.make_line())
        self.sec_msg = self._status(lay)
        if a.has_password:
            self.old_pw = W.PasswordField("Current password")
            self.new_pw = W.PasswordField("New password")
            self.new_pw2 = W.PasswordField("Repeat new password")
            lay.addWidget(W.make_label("Change password", "h2"))
            for cap, box in (("Current password", self.old_pw), ("New password", self.new_pw), ("Repeat new password", self.new_pw2)):
                lay.addWidget(W.Field(cap, box))
            self.pw_btn = W.make_button("Change password", "", self._change_password)
            lay.addWidget(self.pw_btn, 0, Qt.AlignLeft)
        else:
            self.new_pw = W.PasswordField("New password")
            self.new_pw2 = W.PasswordField("Repeat new password")
            lay.addWidget(W.make_label("Add a password", "h2"))
            lay.addWidget(W.make_label("You sign in with Google. A password also lets you sign in without Google, gives you "
                                       "recovery codes and turns on the encrypted cloud backup.", "hint"))
            lay.addWidget(W.Field("New password", self.new_pw))
            lay.addWidget(W.Field("Repeat new password", self.new_pw2))
            self.pw_btn = W.make_button("Add password", "", self._add_password)
            lay.addWidget(self.pw_btn, 0, Qt.AlignLeft)
        lay.addWidget(W.make_line())
        self.codes_label = W.make_label("", "sub")
        lay.addWidget(self.codes_label)
        self.codes_btn = W.make_button("Make new recovery codes…", "", self._new_codes)
        lay.addWidget(self.codes_btn, 0, Qt.AlignLeft)
        self._codes_refresh()

    def _codes_refresh(self) -> None:
        a = self.acct
        if not a.has_password:
            self.codes_label.setText("Recovery codes come with a password.")
            self.codes_btn.setEnabled(False)
            return
        left = self.flow.db.recovery_codes_left(a.id)
        self.codes_label.setText(f"{left} recovery code{'s' if left != 1 else ''} left.")
        self.codes_btn.setEnabled(True)

    def _save_stay(self) -> None:
        value = str(self.stay.currentData() or "7")
        self._run(lambda: self.flow.save_profile(stay=value), lambda res: self._say(
            self.sec_msg, "Saved." if res.ok else res.message, res.ok), (self.stay_btn,), self.sec_msg, "Saving…")

    def _passwords(self):
        new, new2 = self.new_pw.text(), self.new_pw2.text()
        problem = self.flow.check_password(self.acct.email, self.acct.full_name, new)
        if problem:
            self._say(self.sec_msg, problem, False)
        elif new != new2:
            self._say(self.sec_msg, "The two new passwords don't match.", False)
        else:
            return new
        return None

    def _change_password(self) -> None:
        new = self._passwords()
        if new is None:
            return
        old = self.old_pw.text()
        self._run(lambda: self.flow.change_password(old, new), self._pw_done, (self.pw_btn,), self.sec_msg, "Changing…")

    def _pw_done(self, res) -> None:
        for box in (self.old_pw, self.new_pw, self.new_pw2):
            box.clear()
        self._say(self.sec_msg, ("Password changed. " + " ".join(res.notes)).strip() if res.ok else res.message, res.ok)
        self._badges()

    def _add_password(self) -> None:
        new = self._passwords()
        if new is None:
            return
        self._run(lambda: self.flow.add_password(new), self._added, (self.pw_btn,), self.sec_msg, "Adding…")

    def _added(self, res) -> None:
        self.new_pw.clear()
        self.new_pw2.clear()
        self._say(self.sec_msg, ("Password added. " + " ".join(res.notes)).strip() if res.ok else res.message, res.ok)
        if res.ok:
            show_codes(self, res.recovery_codes, self.acct.email)
            self._say(self.sec_msg, "Password added. Reopen this window to see the new sign-in options.", True)
            self._codes_refresh()
            self._badges()

    def _new_codes(self) -> None:
        password = self._ask_password("Enter your password to make new recovery codes. The old ones stop working.")
        if password is None:
            return
        self._run(lambda: self.flow.new_recovery_codes(password), self._codes_done, (self.codes_btn,), self.sec_msg, "Working…")

    def _codes_done(self, res) -> None:
        if not res.ok:
            self._say(self.sec_msg, res.message, False)
            return
        self._say(self.sec_msg, "", True)
        show_codes(self, res.recovery_codes, self.acct.email)
        self._codes_refresh()

    # -- cloud backup
    def _cloud_card(self) -> None:
        lay = self._card("Cloud backup", "Your profile, settings and remembered facts are encrypted on this PC before they "
                                         "leave it. API keys, PINs and locations are never uploaded.")
        self.cloud_label = W.make_label("", "sub")
        lay.addWidget(self.cloud_label)
        self.cloud_msg = self._status(lay)
        row = QHBoxLayout()
        self.cloud_main = W.make_button("", "", self._cloud_main)
        self.cloud_off = W.make_button("Turn off…", "link", self._cloud_turn_off)
        row.addWidget(self.cloud_main)
        row.addWidget(self.cloud_off)
        row.addStretch(1)
        lay.addLayout(row)
        self._cloud_refresh()

    def _cloud_refresh(self) -> None:
        state = self.acct.cloud_state
        self.cloud_label.setText(_CLOUD_TEXT.get(state, ""))
        self.cloud_main.setText({"linked": "Sync now", "off": "Turn on…", "pending": "Finish the link…",
                                 "relink": "Fix the backup…"}.get(state, "Sync now"))
        self.cloud_off.setVisible(state in ("linked", "pending", "relink"))
        self._badges()

    def _cloud_main(self) -> None:
        state = self.acct.cloud_state
        if state == "linked":
            self._run(self.flow.sync_now, lambda out: self._say(self.cloud_msg, out[1], out[0]),
                      (self.cloud_main,), self.cloud_msg, "Syncing…")
            return
        if not self.acct.has_password:
            self._say(self.cloud_msg, "Add a password first (Sign-in and security). The backup is locked with it.", False)
            return
        password = self._ask_password("Enter your EV password. It locks the backup.")
        if password is None:
            return
        if state == "relink":
            self._relink(password)
            return
        self._run(lambda: self.flow.enable_cloud(password), self._cloud_done, (self.cloud_main,), self.cloud_msg, "Turning on…")

    def _relink(self, password: str) -> None:
        old, ok = QInputDialog.getText(self, "Cloud password",
                                       "Type the password the cloud account had before. Leave it empty if you don't remember it "
                                       "and EV will email you a code instead (the old backup can't be read then).",
                                       QLineEdit.Password)
        if not ok:
            return
        if old:
            self._run(lambda: self.flow.relink_cloud(password, cloud_password=old), self._cloud_done,
                      (self.cloud_main,), self.cloud_msg, "Fixing…")
            return
        sent = self.flow.send_cloud_code()
        if not sent[0]:
            self._say(self.cloud_msg, sent[1], False)
            return
        code, ok = QInputDialog.getText(self, "Code from the email", "Enter the code that was emailed to you:")
        if ok and code.strip():
            self._run(lambda: self.flow.relink_cloud(password, emailed_code=code.strip()), self._cloud_done,
                      (self.cloud_main,), self.cloud_msg, "Fixing…")

    def _cloud_done(self, res) -> None:
        self._say(self.cloud_msg, (" ".join(res.notes) or "Done.") if res.ok else res.message, res.ok)
        self._cloud_refresh()

    def _cloud_turn_off(self) -> None:
        box = QMessageBox(self)
        box.setWindowTitle("Turn off cloud backup")
        box.setText("Turn off cloud backup on this PC?")
        box.setInformativeText("You can also delete the copy that is already in the cloud.")
        keep = box.addButton("Turn off, keep the backup", QMessageBox.AcceptRole)
        wipe = box.addButton("Turn off and delete the backup", QMessageBox.DestructiveRole)
        box.addButton(QMessageBox.Cancel)
        box.exec()
        clicked = box.clickedButton()
        if clicked not in (keep, wipe):
            return
        delete = clicked is wipe
        self._run(lambda: self.flow.disable_cloud(delete_backup=delete), self._cloud_done,
                  (self.cloud_main, self.cloud_off), self.cloud_msg, "Turning off…")

    # -- your data
    def _data_card(self) -> None:
        lay = self._card("Your data", "Everything EV keeps for this account is on this PC. You can take a copy or delete it all.")
        self.data_msg = self._status(lay)
        row = QHBoxLayout()
        self.export_btn = W.make_button("Download a copy of my data…", "", self._export)
        self.delete_btn = W.make_button("Delete my account…", "", self._delete)
        row.addWidget(self.export_btn)
        row.addWidget(self.delete_btn)
        row.addStretch(1)
        lay.addLayout(row)

    def _export(self) -> None:
        path, _f = QFileDialog.getSaveFileName(self, "Save a copy of my data", str(Path.home() / "EV-AI-my-data.json"),
                                               "JSON files (*.json)")
        if not path:
            return
        self._run(lambda: self.flow.export_data(Path(path)),
                  lambda res: self._say(self.data_msg, f"Saved to {res.message}" if res.ok else res.message, res.ok),
                  (self.export_btn,), self.data_msg, "Saving…")

    def _delete(self) -> None:
        a = self.acct
        sure = QMessageBox.warning(self, "Delete my account",
                                   "This deletes your EV account, your settings, memories and chats on this PC, and your cloud "
                                   "backup. It cannot be undone.\n\nDelete everything?", QMessageBox.Yes | QMessageBox.Cancel,
                                   QMessageBox.Cancel)
        if sure != QMessageBox.Yes:
            return
        if a.has_password:
            password, typed = self._ask_password("Enter your password to confirm."), ""
            if password is None:
                return
        else:
            password = ""
            typed, ok = QInputDialog.getText(self, "Confirm", "Type your Gmail address to confirm:")
            if not ok:
                return
        self._run(lambda: self.flow.delete_account(password, typed), self._deleted,
                  (self.delete_btn, self.export_btn), self.data_msg, "Deleting…")

    def _deleted(self, res) -> None:
        if not res.ok:
            self._say(self.data_msg, res.message, False)
            return
        QMessageBox.information(self, "Account deleted", " ".join([res.message] + list(res.notes)))
        from ui.accounts_dialog import _restart_app
        self.accept()
        _restart_app()

    # -- sign out
    def _sign_out(self) -> None:
        self.flow.sign_out()
        from ui.accounts_dialog import _restart_app
        self.accept()
        _restart_app()
