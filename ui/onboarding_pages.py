"""
ui/onboarding_pages.py
----------------------
The screens of the sign-in window that are not sign-up steps: welcome, sign in, forgot password, the recovery-codes
page and the "setting up EV" page. ui/onboarding.py owns the window and moves between them; ui/onboarding_steps.py has
the five sign-up steps.

Every slow call (hashing, the network, Google) goes through Page.run(), which keeps the screen responsive and hands the
answer back on the GUI thread. The screens hold no account logic: they call core/account_flow.py and show what it says.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLineEdit, QScrollArea, QVBoxLayout,
    QWidget,
)

from core import passwords
from ui import onboarding_widgets as W
from ui.startup_screen import _SegBar, _SpinLogo


class Page(QWidget):
    """One screen: a title and a line under it, the form, a message line and the buttons."""

    def __init__(self, win, title: str, sub: str = "", narrow: bool = False):
        super().__init__()
        self.win = win
        self.primary = None
        self._primary_text = ""
        self._nav: list = []                    # buttons that are switched off while something is running
        self._google_job = 0
        self._lock_left = 0
        self._lock_timer = None
        side = 84 if narrow else 44
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.holder = QWidget()
        self.scroll.setWidget(self.holder)
        self.body = QVBoxLayout(self.holder)
        self.body.setContentsMargins(side, 6, side, 12)
        self.body.setSpacing(14)
        self.kicker = W.make_label("", "label", wrap=False)
        self.kicker.setVisible(False)
        self.body.addWidget(self.kicker)
        self.title = W.make_label(title, "h1")
        self.body.addWidget(self.title)
        self.sub = W.make_label(sub, "sub")
        self.sub.setVisible(bool(sub))
        self.body.addWidget(self.sub)
        outer.addWidget(self.scroll, 1)
        foot = QWidget()
        self.foot = QVBoxLayout(foot)
        self.foot.setContentsMargins(side, 8, side, 26)
        self.foot.setSpacing(10)
        self.msg = W.make_label("", "err")
        self.msg.setVisible(False)
        self.foot.addWidget(self.msg)
        self.cancel = W.make_button("Cancel Google sign-in", "link", self.cancel_google)
        self.cancel.setVisible(False)
        self.foot.addWidget(self.cancel, 0, Qt.AlignHCenter)
        self.buttons = QHBoxLayout()
        self.buttons.setSpacing(10)
        self.foot.addLayout(self.buttons)
        outer.addWidget(foot)

    def showEvent(self, event) -> None:
        """Every screen is filled in by its subclass after this constructor, so the width fix runs on first show:
        long text wraps and boxes may shrink, so nothing is wider than the pane and cut off at the edge."""
        if not getattr(self, "_fitted", False):
            self._fitted = True
            try:
                from ui.fitwidth import fit
                fit(self.holder, gentle=True)
                self.setMinimumWidth(0)
                self.holder.setMinimumWidth(0)
            except Exception:                                      # noqa: BLE001
                pass
        super().showEvent(event)

    # ------------------------------------------------------------------ small helpers for the screens
    def nav(self, button):
        """Registers a button that must be off while something is running (so nobody leaves the screen mid-sign-in)."""
        self._nav.append(button)
        return button

    def set_primary(self, button) -> None:
        self.primary = button
        self._primary_text = button.text()
        self.nav(button)

    def set_primary_text(self, text: str) -> None:
        self._primary_text = text
        if self.primary is not None and self._lock_left <= 0:
            self.primary.setText(text)

    def show_message(self, text: str, kind: str = "err") -> None:
        self.msg.setProperty("role", kind)
        W.repolish(self.msg)
        self.msg.setText(text or "")
        self.msg.setVisible(bool(text))

    def clear_message(self) -> None:
        self.show_message("")

    def on_show(self) -> None:
        """Called each time the screen is shown."""
        self.clear_message()
        self.cancel.setVisible(bool(self._google_job))

    def focus_soon(self, widget) -> None:
        QTimer.singleShot(90, widget.setFocus)

    def submit(self) -> None:
        if self.primary is not None and self.primary.isEnabled():
            self.primary.click()

    def set_busy(self, on: bool, text: str = "") -> None:
        self.holder.setEnabled(not on)
        for button in self._nav:
            button.setEnabled(not on and not (button is self.primary and self._lock_left > 0))
        if self.primary is not None and self._lock_left <= 0:
            self.primary.setText(text if (on and text) else self._primary_text)

    def run(self, fn, callback, busy: str = "") -> int:
        """Runs fn() off the screen thread. callback(answer) runs on it, unless fn raised: then a plain message is shown."""
        if busy:
            self.set_busy(True, busy)

        def back(out) -> None:
            if busy:
                self.set_busy(False)
            if isinstance(out, BaseException):
                self.show_message("Something went wrong (" + (str(out) or type(out).__name__) + "). Please try again.")
                return
            callback(out)
        return self.win.jobs.run(fn, back)

    # ------------------------------------------------------------------ Continue with Google
    def start_google(self, then) -> None:
        """Opens Google's account chooser in the browser. then(identity) runs on this thread once Google answers."""
        if self._google_job:
            return
        from core import google_account
        try:
            available = bool(google_account.can_sign_in())
        except Exception:                                      # noqa: BLE001
            available = False
        if not available:
            self.show_message("Google sign-in isn't set up in this copy of EV AI yet. Use your Gmail and a password instead.")
            return
        self.clear_message()
        self.set_busy(True, "Waiting for Google…")
        self.cancel.setVisible(True)
        flow = self.win.flow
        self._google_job = self.win.jobs.run(lambda: flow.google_identity(), lambda out: self._google_back(out, then))

    def cancel_google(self) -> None:
        if self._google_job:
            self.win.jobs.cancel(self._google_job)             # the browser tab may stay open; its answer is ignored
            self._google_job = 0
        self.cancel.setVisible(False)
        self.set_busy(False)

    def _google_back(self, out, then) -> None:
        self._google_job = 0
        self.cancel.setVisible(False)
        self.set_busy(False)
        if isinstance(out, BaseException):
            self.show_message("Google sign-in failed (" + (str(out) or type(out).__name__) + ").")
        elif not out.ok:
            self.show_message(out.message or "Google sign-in didn't finish.")
        else:
            then(out.identity)

    # ------------------------------------------------------------------ too many wrong tries
    def lock_for(self, seconds: int) -> None:
        """Switches the main button off with a countdown (the account is locked for a while after wrong tries)."""
        self._lock_left = max(1, int(seconds))
        if self._lock_timer is None:
            self._lock_timer = QTimer(self)
            self._lock_timer.timeout.connect(self._lock_tick)
        self._lock_timer.start(1000)
        self._show_lock()

    def _show_lock(self) -> None:
        if self.primary is not None:
            self.primary.setEnabled(False)
            self.primary.setText("Try again in " + W.fmt_wait(self._lock_left))

    def _lock_tick(self) -> None:
        self._lock_left -= 1
        if self._lock_left <= 0:
            self._lock_left = 0
            self._lock_timer.stop()
            if self.primary is not None:
                self.primary.setEnabled(True)
                self.primary.setText(self._primary_text)
            self.clear_message()
        else:
            self._show_lock()


# ====================================================================== welcome
class WelcomePage(Page):
    """The very first screen on a PC with no accounts."""

    def __init__(self, win):
        super().__init__(win, "Meet EV.", "Your personal AI assistant, set up around you in about a minute.", narrow=True)
        self.body.addSpacing(4)
        for line in ("Talk to EV by voice or text. It looks after your PC, your messages and your day.",
                     "Your account keeps your voice, language and style, so EV feels the same every time you sign in.",
                     "Everything stays on this PC. A cloud backup is optional and locked with your password."):
            self.body.addWidget(W.make_label(line, "sub"))
        self.body.addStretch(1)
        self.primary = W.make_button("Create my account", "primary", lambda: win.start_register())
        self.set_primary(self.primary)
        self.google = self.nav(W.make_button("Continue with Google", "", self._google))
        self.have = self.nav(W.make_button("I already have an account", "link", lambda: win.go("login")))
        self.foot.insertWidget(1, self.primary)
        self.foot.insertWidget(2, self.google)
        self.foot.insertWidget(3, self.have, 0, Qt.AlignHCenter)

    def _google(self) -> None:
        self.start_google(lambda ident: self.win.google_continue(self, ident, None))


# ====================================================================== sign in
class LoginPage(Page):
    def __init__(self, win):
        super().__init__(win, "Welcome back", "Sign in to your EV account to continue.", narrow=True)
        self.email = QLineEdit()
        self.email.setPlaceholderText("name@gmail.com")
        self.email.setMaxLength(254)
        self.f_email = W.Field("Gmail", self.email)
        self.password = W.PasswordField("Your password")
        self.f_password = W.Field("Password", self.password)
        self.stay = W.Check("Keep me signed in on this PC")
        self.stay.setChecked(True)
        forgot = self.nav(W.make_button("Forgot password?", "link", lambda: win.go("forgot")))
        row = QHBoxLayout()
        row.addWidget(self.stay)
        row.addStretch(1)
        row.addWidget(forgot)
        self.body.addWidget(self.f_email)
        self.body.addWidget(self.f_password)
        self.body.addLayout(row)
        self.restore_hint = W.make_label("Made your account on another PC? Sign in with the same Gmail and password and EV "
                                         "restores it here from your encrypted cloud backup.", "hint")
        self.body.addWidget(self.restore_hint)
        self.body.addStretch(1)
        self.email.returnPressed.connect(self.submit)
        self.password.returnPressed.connect(self.submit)
        self.primary = W.make_button("Sign in", "primary", self._submit)
        self.set_primary(self.primary)
        self.google = self.nav(W.make_button("Continue with Google", "", self._google))
        self.create = self.nav(W.make_button("New to EV? Create an account", "link", lambda: win.start_register()))
        self.foot.insertWidget(1, self.primary)
        self.foot.insertWidget(2, self.google)
        self.foot.insertWidget(3, self.create, 0, Qt.AlignHCenter)

    def on_show(self) -> None:
        super().on_show()
        self.f_email.clear_error()
        self.f_password.clear_error()
        self.password.clear()
        if not self.email.text().strip():
            try:
                self.email.setText(self.win.flow.last_email() or "")
            except Exception:                                  # noqa: BLE001
                pass
        self.restore_hint.setVisible(self.win.kind == "first_run")
        self.focus_soon(self.password.line if self.email.text().strip() else self.email)

    def set_email(self, email: str) -> None:
        self.email.setText(email or "")

    def _submit(self) -> None:
        self.f_email.clear_error()
        self.f_password.clear_error()
        self.clear_message()
        email, password = self.email.text().strip(), self.password.text()
        bad = False
        if not email:
            self.f_email.set_error("Enter your Gmail address.")
            bad = True
        if not password:
            self.f_password.set_error("Enter your password.")
            bad = True
        if bad:
            return
        stay = self.stay.isChecked()
        flow = self.win.flow
        self.run(lambda: flow.login(email, password, stay), self._after, "Signing in…")

    def _after(self, res) -> None:
        self.password.clear()
        if res.ok:
            self.win.signed_in(res)
            return
        self.show_message(res.message or "Couldn't sign in. Please try again.")
        if res.retry_after:
            self.lock_for(res.retry_after)

    def _google(self) -> None:
        self.start_google(lambda ident: self.win.google_continue(self, ident, self.stay.isChecked()))


# ====================================================================== forgot password
class ForgotPage(Page):
    METHODS = (("code", "Recovery code"), ("google", "Google"), ("email", "Email code"))

    def __init__(self, win):
        super().__init__(win, "Reset your password", "Prove it's you, then choose a new password.", narrow=True)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.chips: dict = {}
        chips = QHBoxLayout()
        chips.setSpacing(8)
        for key, label in self.METHODS:
            chip = W.make_chip(label, key == "code")
            self.group.addButton(chip)
            self.nav(chip)
            self.chips[key] = chip
            chip.toggled.connect(self._method_changed)
            chips.addWidget(chip)
        chips.addStretch(1)
        self.body.addLayout(chips)
        self.email = QLineEdit()
        self.email.setPlaceholderText("name@gmail.com")
        self.email.setMaxLength(254)
        self.f_email = W.Field("Gmail", self.email)
        self.code = QLineEdit()
        self.code.setPlaceholderText("XXXX-XXXX-XXXX-XXXX")
        self.code.setMaxLength(40)
        self.f_code = W.Field("Recovery code", self.code,
                              "One of the 8 codes you saved when you made your account. Each one works once.")
        self.mail_code = QLineEdit()
        self.mail_code.setPlaceholderText("Code from the email")
        self.mail_code.setMaxLength(12)
        self.f_mail = W.Field("Code from the email", self.mail_code)
        self.send = W.make_button("Email me a code", "", self._send_code)
        self.google_note = W.make_label("Google will ask you to choose the account for this Gmail. EV never sees your "
                                        "Google password.", "hint")
        self.pw = W.PasswordField("New password")
        self.f_pw = W.Field("New password", self.pw)
        self.strength = W.StrengthBar()
        self.pw2 = W.PasswordField("Repeat the new password")
        self.f_pw2 = W.Field("Repeat new password", self.pw2)
        for widget in (self.f_email, self.f_code, self.f_mail, self.send, self.google_note, self.f_pw, self.strength,
                       self.f_pw2):
            self.body.addWidget(widget)
        self.body.addStretch(1)
        self.pw.textChanged.connect(self._strength)
        for box in (self.email, self.code, self.mail_code):
            box.returnPressed.connect(self.submit)
        self.pw.returnPressed.connect(self.submit)
        self.pw2.returnPressed.connect(self.submit)
        back = self.nav(W.make_button("Back to sign in", "link", lambda: win.go("login")))
        self.primary = W.make_button("Reset password", "primary", self._submit)
        self.set_primary(self.primary)
        self.buttons.addWidget(back)
        self.buttons.addStretch(1)
        self.buttons.addWidget(self.primary)
        self._send_left = 0
        self._send_timer = None
        self._method_changed(True)

    def method(self) -> str:
        for key, chip in self.chips.items():
            if chip.isChecked():
                return key
        return "code"

    def _method_changed(self, checked: bool) -> None:
        if not checked:
            return
        m = self.method()
        self.f_code.setVisible(m == "code")
        self.f_mail.setVisible(m == "email")
        self.send.setVisible(m == "email")
        self.google_note.setVisible(m == "google")
        self.set_primary_text("Confirm with Google and reset" if m == "google" else "Reset password")
        self.clear_message()

    def _strength(self, text: str) -> None:
        score, word = passwords.strength(text)
        self.strength.set_strength(score, word if text else "")

    def on_show(self) -> None:
        super().on_show()
        for field in (self.f_email, self.f_code, self.f_mail, self.f_pw, self.f_pw2):
            field.clear_error()
        for box in (self.code, self.mail_code):
            box.clear()
        self.pw.clear()
        self.pw2.clear()
        if not self.email.text().strip():
            login = self.win.pages.get("login")
            if login is not None:
                self.email.setText(login.email.text())
        self.focus_soon(self.email)

    # -- emailed one-time code
    def _send_code(self) -> None:
        self.f_email.clear_error()
        email = self.email.text().strip()
        if not email:
            self.f_email.set_error("Enter your Gmail address first.")
            return
        self.send.setEnabled(False)
        flow = self.win.flow
        self.run(lambda: flow.send_email_code(email), self._sent)

    def _sent(self, out) -> None:
        ok, message = out
        self.show_message(message, "ok" if ok else "err")
        if not ok:
            self.send.setEnabled(True)
            return
        self._send_left = 30
        if self._send_timer is None:
            self._send_timer = QTimer(self)
            self._send_timer.timeout.connect(self._send_tick)
        self._send_timer.start(1000)
        self.send.setText("Send again in 30s")

    def _send_tick(self) -> None:
        self._send_left -= 1
        if self._send_left <= 0:
            self._send_timer.stop()
            self.send.setEnabled(True)
            self.send.setText("Email me a code")
        else:
            self.send.setText(f"Send again in {self._send_left}s")

    # -- reset
    def _submit(self) -> None:
        for field in (self.f_email, self.f_code, self.f_mail, self.f_pw, self.f_pw2):
            field.clear_error()
        self.clear_message()
        method = self.method()
        email = self.email.text().strip()
        pw, pw2 = self.pw.text(), self.pw2.text()
        flow = self.win.flow
        bad = False
        if not email:
            self.f_email.set_error("Enter your Gmail address.")
            bad = True
        if method == "code" and not self.code.text().strip():
            self.f_code.set_error("Enter one of your recovery codes.")
            bad = True
        if method == "email" and not self.mail_code.text().strip():
            self.f_mail.set_error("Enter the code from the email.")
            bad = True
        problem = flow.check_password(email, "", pw)
        if problem:
            self.f_pw.set_error(problem)
            bad = True
        elif pw != pw2:
            self.f_pw2.set_error("The two passwords don't match.")
            bad = True
        if bad:
            return
        if method == "google":
            self.start_google(lambda ident: self._with_identity(ident, pw))
        elif method == "code":
            code = self.code.text()
            self.run(lambda: flow.recover_with_code(email, code, pw), self._after, "Resetting…")
        else:
            code = self.mail_code.text()
            self.run(lambda: flow.recover_with_email_code(email, code, pw), self._after, "Resetting…")

    def _with_identity(self, identity: dict, password: str) -> None:
        flow = self.win.flow
        self.run(lambda: flow.recover_with_google(identity, password), self._after, "Resetting…")

    def _after(self, res) -> None:
        self.pw.clear()
        self.pw2.clear()
        if res.ok:
            self.win.signed_in(res)
            return
        self.show_message(res.message or "That didn't work. Please try again.")
        if res.retry_after:
            self.lock_for(res.retry_after)


# ====================================================================== recovery codes
class CodesPage(Page):
    def __init__(self, win):
        super().__init__(win, "Save your recovery codes",
                         "If you ever forget your password, one of these codes gets you back in. Each one works once. "
                         "Keep them somewhere safe that isn't only this PC.")
        self.codes: list = []
        self.email = ""
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(10)
        self.cells: list = []
        for i in range(8):
            cell = W.make_label("", "code", wrap=False)
            cell.setAlignment(Qt.AlignCenter)
            cell.setTextInteractionFlags(Qt.TextSelectableByMouse)
            grid.addWidget(cell, i // 2, i % 2)
            self.cells.append(cell)
        self.body.addLayout(grid)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(W.make_button("Copy all", "", self._copy))
        row.addWidget(W.make_button("Save as a file…", "", self._save))
        row.addStretch(1)
        self.body.addLayout(row)
        self.saved = W.Check("I've saved these codes somewhere safe")
        self.saved.toggled.connect(self._gate)
        self.body.addWidget(self.saved)
        self.body.addWidget(W.make_label("Without a password or a recovery code, nobody can reset your account, not even EV. "
                                         "You can make new codes any time in Settings.", "hint"))
        self.body.addStretch(1)
        self.primary = W.make_button("Continue", "primary", lambda: win.after_codes())
        self.set_primary(self.primary)
        self.buttons.addStretch(1)
        self.buttons.addWidget(self.primary)
        self.primary.setEnabled(False)

    def show_codes(self, codes, email: str = "") -> None:
        self.codes = list(codes or [])
        self.email = email
        for i, cell in enumerate(self.cells):
            cell.setText(self.codes[i] if i < len(self.codes) else "")
            cell.setVisible(i < len(self.codes))
        self.saved.setChecked(False)
        self.primary.setEnabled(False)

    def _gate(self, checked: bool) -> None:
        self.primary.setEnabled(bool(checked))

    def _codes_text(self) -> str:
        head = "EV AI recovery codes" + (f" for {self.email}" if self.email else "")
        return (head + "\nEach code can be used once to reset your password if you forget it.\n"
                       "Keep this somewhere safe and private.\n\n" + "\n".join(self.codes) + "\n")

    def _copy(self) -> None:
        QApplication.clipboard().setText(self._codes_text())
        self.show_message("Copied. Paste them somewhere safe.", "ok")

    def _save(self) -> None:
        start = str(Path.home() / "EV-AI-recovery-codes.txt")
        path, _filter = QFileDialog.getSaveFileName(self, "Save recovery codes", start, "Text files (*.txt)")
        if not path:
            return
        try:
            Path(path).write_text(self._codes_text(), encoding="utf-8")
        except OSError as e:
            self.show_message(f"The file couldn't be saved ({e}).")
            return
        self.show_message("Saved. Keep that file somewhere private.", "ok")


# ====================================================================== setting up
class LoadingPage(Page):
    STATUS = ("Securing your profile…", "Shaping EV around you…", "Tuning voice and language…", "Preparing your dashboard…")

    def __init__(self, win):
        super().__init__(win, "Setting up EV for you", "", narrow=True)
        self._continued = True
        self._on_continue = None
        self._value = 0.0
        self._ticks = 0
        self.title.setAlignment(Qt.AlignHCenter)
        self.sub.setAlignment(Qt.AlignHCenter)
        self.body.insertStretch(0, 1)
        self.logo = _SpinLogo(132)
        self.body.insertWidget(2, self.logo, 0, Qt.AlignHCenter)          # above the title (0 is the stretch, 1 the kicker)
        self.bar = _SegBar()
        self.body.addWidget(self.bar)
        self.status = W.make_label("", "sub")
        self.status.setAlignment(Qt.AlignHCenter)
        self.body.addWidget(self.status)
        self.notes = QVBoxLayout()
        self.notes.setSpacing(6)
        self.body.addLayout(self.notes)
        self.cont = W.make_button("Continue", "primary", self._continue)
        self.cont.setVisible(False)
        self.body.addWidget(self.cont, 0, Qt.AlignHCenter)
        self.body.addStretch(2)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    def begin(self, title: str) -> None:
        self._continued = False
        self._on_continue = None
        self._value, self._ticks = 0.0, 0
        self.title.setText(title)
        self.sub.setText("")
        self.sub.setVisible(False)
        self.bar.setVisible(True)
        self.bar.setValue(0)
        self.status.setVisible(True)
        self.status.setText(self.STATUS[0])
        self._clear_notes()
        self.cont.setVisible(False)
        self._timer.start(70)

    def _tick(self) -> None:
        self._ticks += 1
        self._value += (90.0 - self._value) * 0.035
        self.bar.setValue(int(self._value))
        if self._ticks % 14 == 0:
            self.status.setText(self.STATUS[(self._ticks // 14) % len(self.STATUS)])

    def _clear_notes(self) -> None:
        while self.notes.count():
            item = self.notes.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.deleteLater()

    def done(self, first_name: str, notes, on_continue) -> None:
        """Shows 'Welcome, <name>.' and carries on by itself, unless there are notes to read first."""
        self._timer.stop()
        self._continued = False
        self._on_continue = on_continue
        self.bar.setValue(100)
        self.title.setText(f"Welcome, {first_name}." if first_name else "You're all set.")
        self.sub.setText("EV is ready.")
        self.sub.setVisible(True)
        self.status.setVisible(False)
        self._clear_notes()
        notes = [str(n) for n in (notes or []) if n][:3]
        for note in notes:
            self.notes.addWidget(W.make_label(note, "hint"))
        if notes:
            self.cont.setVisible(True)
        else:
            QTimer.singleShot(1100, self._continue)

    def _continue(self) -> None:
        if self._continued:
            return
        self._continued = True
        callback, self._on_continue = self._on_continue, None
        if callback is not None:
            callback()
