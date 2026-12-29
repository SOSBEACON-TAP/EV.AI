"""
ui/onboarding.py
----------------
EV's first screen: the sign-in / sign-up window and the gate main.py runs before the app opens.

  * first launch on a PC (no accounts): welcome -> five setup steps -> recovery codes -> "setting up EV"
  * an existing account: sign in (Gmail + password, or Google), or reset a forgotten password
  * a remembered sign-in that is still valid: no window at all, EV opens straight away

The window holds no account logic. core/account_flow.py does the real work; the screens call it from a worker thread
(Jobs) and show what it says. Screens are in ui/onboarding_pages.py and ui/onboarding_steps.py.
"""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import (
    QGraphicsOpacityEffect, QHBoxLayout, QLabel, QStackedWidget, QVBoxLayout, QWidget,
)

from core import account_flow
from ui import onboarding_widgets as W
from ui.onboarding_pages import CodesPage, ForgotPage, LoadingPage, LoginPage, WelcomePage
from ui.onboarding_steps import AboutStep, AccountStep, EvStep, PrivacyStep, StartupStep
from ui.startup_screen import _SpinLogo

STEPS = ("reg1", "reg2", "reg3", "reg4", "reg5")


class Draggable(QWidget):
    """A part of the frameless window that moves it when dragged."""

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            handle = self.window().windowHandle()
            try:
                if handle is not None and handle.startSystemMove():
                    event.accept()
                    return
            except Exception:                                      # noqa: BLE001
                pass
        super().mousePressEvent(event)


class OnboardingWindow(W.Backdrop):
    finished = Signal(object, object)        # (Account, notes) once someone is signed in and set up
    quit_requested = Signal()

    def __init__(self, flow, kind: str):
        super().__init__()
        self.flow = flow
        self.kind = kind                      # "first_run" or "login"
        self.mode = "register"                # "setup" for an account that exists but never finished the setup screens
        self.identity: dict = {}              # who Google said they are, while signing up with Google
        self.account = None
        self.avatar_png = None
        self.notes: list = []
        self.jobs = W.Jobs(self)
        self._allow_close = False
        self._welcomed = None
        self.setWindowTitle("EV AI")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowMinimizeButtonHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_QuitOnClose, False)       # closing this window never quits the app by itself
        self._build()
        self._place()
        self.go("welcome" if kind == "first_run" else "login")

    # ------------------------------------------------------------------ layout
    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.content = QWidget()
        self.content.setStyleSheet(W.QSS)                     # only on the content, so dialogs opened from here look normal
        root.addWidget(self.content)
        lay = QHBoxLayout(self.content)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self._brand_panel())
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        bar = Draggable()
        bar_row = QHBoxLayout(bar)
        bar_row.setContentsMargins(12, 10, 14, 0)
        bar_row.addStretch(1)
        bar_row.addWidget(W.make_button("–", "winbtn", self.showMinimized))
        bar_row.addWidget(W.make_button("✕", "closebtn", lambda: self.quit_requested.emit()))
        right.addWidget(bar)
        self.stack = QStackedWidget()
        right.addWidget(self.stack, 1)
        lay.addLayout(right, 1)
        self.pages: dict = {}
        for key, page in (("welcome", WelcomePage(self)), ("login", LoginPage(self)), ("forgot", ForgotPage(self)),
                          ("reg1", AccountStep(self)), ("reg2", AboutStep(self)), ("reg3", EvStep(self)),
                          ("reg4", StartupStep(self)), ("reg5", PrivacyStep(self)), ("codes", CodesPage(self)),
                          ("loading", LoadingPage(self))):
            self.pages[key] = page
            self.stack.addWidget(page)

    def _brand_panel(self) -> QWidget:
        panel = Draggable()
        panel.setFixedWidth(330)
        col = QVBoxLayout(panel)
        col.setContentsMargins(34, 40, 26, 28)
        col.setSpacing(10)
        col.addStretch(1)
        col.addWidget(_SpinLogo(168), 0, Qt.AlignHCenter)
        name = QLabel("EV AI")
        name.setProperty("role", "brand")
        font = QFont(name.font())
        font.setLetterSpacing(QFont.AbsoluteSpacing, 7)
        name.setFont(font)
        name.setAlignment(Qt.AlignHCenter)
        col.addWidget(name)
        tag = W.make_label("Your personal AI assistant", "sub")
        tag.setAlignment(Qt.AlignHCenter)
        col.addWidget(tag)
        col.addSpacing(18)
        for text in ("Private by design. Your data stays on this PC.",
                     "Cloud backup is optional and locked with your password.",
                     "Your voice, language and style follow you, not the PC."):
            row = QHBoxLayout()
            row.setSpacing(10)
            dot = QLabel("●")
            dot.setStyleSheet("color: #4cc9f0; font-size: 8px;")
            row.addWidget(dot, 0, Qt.AlignTop)
            row.addWidget(W.make_label(text, "sub"), 1)
            col.addLayout(row)
        col.addStretch(2)
        try:
            from app_version import VERSION
            col.addWidget(W.make_label(f"Version {VERSION}", "hint", wrap=False))
        except Exception:                                          # noqa: BLE001
            pass
        return panel

    def _place(self) -> None:
        screen = QGuiApplication.primaryScreen()
        avail = screen.availableGeometry() if screen is not None else None
        width, height = 1020, 700
        if avail is not None:
            width, height = min(width, avail.width() - 40), min(height, avail.height() - 40)
        self.setMinimumSize(min(820, width), min(540, height))
        self.resize(width, height)
        if avail is not None:
            self.move(avail.x() + (avail.width() - width) // 2, avail.y() + (avail.height() - height) // 2)

    def show_gate(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()

    # ------------------------------------------------------------------ moving between screens
    def current_page(self):
        return self.stack.currentWidget()

    def go(self, name: str) -> None:
        page = self.pages[name]
        self.stack.setCurrentWidget(page)
        page.on_show()
        self._fade(page)

    def _fade(self, page: QWidget) -> None:
        """A short fade-in. Purely cosmetic: the page is already shown, and the effect is always removed again."""
        try:
            effect = QGraphicsOpacityEffect(page)
            page.setGraphicsEffect(effect)
            anim = QPropertyAnimation(effect, b"opacity", page)
            anim.setDuration(220)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.OutCubic)
            anim.finished.connect(lambda: page.setGraphicsEffect(None))
            anim.start()
            QTimer.singleShot(600, lambda: page.setGraphicsEffect(None))
        except Exception:                                          # noqa: BLE001
            try:
                page.setGraphicsEffect(None)
            except Exception:                                      # noqa: BLE001
                pass

    # ------------------------------------------------------------------ sign-up
    def start_register(self, identity=None, keep: bool = False) -> None:
        """Opens the first sign-up step. `identity` comes from Continue with Google; keep=True is 'use a different account'."""
        self.mode = "register"
        first = self.pages["reg1"]
        if keep:                                                   # leave Google: keep the typed name, free the Gmail box
            self.identity = {}
            first.email.clear()
            first.set_identity({})
            self.go("reg1")
            return
        self.identity = dict(identity or {})
        self.avatar_png = None
        self.account = None
        first.reset_form()
        defaults = self.flow.default_answers()
        for key in STEPS[1:]:
            self.pages[key].load(defaults)
        first.set_identity(self.identity)
        if self.identity:
            first.show_message("There's no EV account for this Gmail yet. Let's make one.", "ok")
        self.go("reg1")
        if self.identity:
            first.show_message("There's no EV account for this Gmail yet. Let's make one.", "ok")

    def start_setup(self, account, notes=None) -> None:
        """An account that exists but never went through the setup screens (restored from the cloud, say)."""
        self.mode = "setup"
        self.account = account
        self.avatar_png = None
        self.notes = list(notes or self.notes)
        answers = {**self.flow.default_answers(), **(account.profile or {})}
        for key in STEPS[1:]:
            self.pages[key].load(answers)
        self.go("reg2")

    def wizard_next(self, page) -> None:
        if not page.validate():
            return
        i = STEPS.index(next(k for k, p in self.pages.items() if p is page))
        if i + 1 < len(STEPS):
            self.go(STEPS[i + 1])
        else:
            self.finish_setup()

    def wizard_back(self, page) -> None:
        i = STEPS.index(next(k for k, p in self.pages.items() if p is page))
        if i == 0:
            self.go("welcome" if self.kind == "first_run" else "login")
        elif self.mode == "setup" and i == 1:
            return
        else:
            self.go(STEPS[i - 1])

    def collect(self):
        answers: dict = {}
        for key in STEPS[1:]:
            answers.update(self.pages[key].answers())
        return answers, self.pages["reg5"].consent()

    def finish_setup(self) -> None:
        answers, consent = self.collect()
        avatar = self.avatar_png
        flow = self.flow
        loading = self.pages["loading"]
        self.go("loading")
        loading.begin("Setting up EV for you")
        if self.mode == "setup":
            def work():
                res = flow.complete_setup(answers, consent)
                if res.ok and avatar:
                    saved = flow.save_avatar(avatar)
                    if not saved.ok:
                        res.notes.append(saved.message)
                return res
        else:
            name, email, password = self.pages["reg1"].values()
            stay, cloud = self.pages["reg5"].stay_value(), self.pages["reg5"].cloud_on()
            identity = dict(self.identity) or None

            def work():
                res = flow.register(email=email, full_name=name, password=password, answers=answers, consent=consent,
                                    identity=identity, stay=stay, cloud=cloud)
                if res.ok and avatar:
                    saved = flow.save_avatar(avatar)
                    if not saved.ok:
                        res.notes.append(saved.message)
                return res
        self.jobs.run(work, self._registered)

    def _registered(self, res) -> None:
        self.pages["loading"]._timer.stop()
        if isinstance(res, BaseException):
            self.go("reg5")
            self.pages["reg5"].show_message("Something went wrong (" + (str(res) or type(res).__name__) + "). Please try again.")
            return
        if not res.ok:
            target = "reg5"
            if self.mode != "setup" and res.code in ("email", "exists", "unverified", "name", "password"):
                target = "reg1"
            self.go(target)
            self.pages[target].show_server_error(res.code, res.message)
            return
        self.account = res.account
        self.notes = list(res.notes or [])
        if res.recovery_codes:
            self.pages["codes"].show_codes(res.recovery_codes, res.account.email)
            self.go("codes")
        else:
            self.after_codes()

    def after_codes(self) -> None:
        self.go("loading")
        acct = self.account
        self.pages["loading"].done(acct.first_name if acct is not None else "", self.notes, self.complete)

    # ------------------------------------------------------------------ signed in
    def signed_in(self, res) -> None:
        """Someone is signed in (res.account). Setup first when their account never went through it."""
        self.account = res.account
        self.notes = list(res.notes or [])
        if res.needs_setup:
            self.start_setup(res.account)
        else:
            self.complete()

    def google_continue(self, page, identity: dict, stay) -> None:
        """After Google answered: sign in when an EV account exists for that Gmail, otherwise start the sign-up with it."""
        flow = self.flow

        def back(res) -> None:
            if res.ok:
                self.signed_in(res)
            elif res.code == "no_account":
                self.start_register(identity)
            else:
                page.show_message(res.message or "That didn't work. Please try again.")
        page.run(lambda: flow.login_google(identity, stay), back, "Signing in…")

    def complete(self) -> None:
        if self._welcomed is not None:
            return
        self._welcomed = self.account
        self.finished.emit(self.account, list(self.notes))

    # ------------------------------------------------------------------ closing
    def allow_close(self) -> None:
        self._allow_close = True

    def closeEvent(self, event) -> None:
        if self._allow_close:
            event.accept()
            return
        event.ignore()
        self.quit_requested.emit()


# ====================================================================== the gate
def run_gate(on_done, on_quit):
    """Called by main.py before the app opens. Calls on_done(account, notes) once someone is signed in: at once when a
    remembered sign-in is still valid, otherwise after the sign-in window. Returns the window (keep a reference) or None."""
    flow = account_flow.Flow()
    account_flow.set_current(flow)
    kind, acct = flow.startup()
    if kind == "resume":
        on_done(acct, [])
        return None
    window = OnboardingWindow(flow, kind)

    def finished(account, notes) -> None:
        window.allow_close()
        window.hide()
        on_done(account, notes)
        QTimer.singleShot(0, window.close)

    window.finished.connect(finished)
    window.quit_requested.connect(on_quit)
    window.show_gate()
    return window
