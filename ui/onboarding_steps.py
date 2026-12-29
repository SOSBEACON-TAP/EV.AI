"""
ui/onboarding_steps.py
----------------------
The five sign-up steps: your account, about you, your EV, start-up and alerts, privacy. Each step can fill itself from a
dict of answers (load) and give its answers back (answers); ui/onboarding.py gathers them and calls the account flow.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QButtonGroup, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLineEdit, QVBoxLayout,
)

from core import passwords, personalise
from core import profile_options as po
from ui import onboarding_widgets as W
from ui.onboarding_pages import Page

PRIVACY_URL = "https://sosbeacon-tap.github.io/privacy.html"
TERMS_URL = "https://sosbeacon-tap.github.io/terms.html"
STAY_CHOICES = (("0", "Ask for my password every time"), ("1", "Keep me signed in for 1 day"),
                ("7", "Keep me signed in for 7 days"), ("30", "Keep me signed in for 30 days"))


def _open(url: str) -> None:
    QDesktopServices.openUrl(QUrl(url))


def _caption(text: str):
    return W.make_label(text.upper(), "label", wrap=False)


class StepPage(Page):
    index = 0
    label = ""

    def __init__(self, win, title: str, sub: str):
        super().__init__(win, title, sub)
        self.steps = W.Steps(5)
        self.body.insertWidget(0, self.steps)
        self.kicker.setVisible(True)
        self.back = self.nav(W.make_button("Back", "", lambda: win.wizard_back(self)))
        self.next = W.make_button("Next", "primary", lambda: win.wizard_next(self))
        self.set_primary(self.next)
        self.buttons.addWidget(self.back)
        self.buttons.addStretch(1)
        self.buttons.addWidget(self.next)

    def on_show(self) -> None:
        super().on_show()
        setup = self.win.mode == "setup"
        total = 4 if setup else 5
        pos = self.index - (1 if setup else 0)
        self.steps.set_steps(total, pos)
        self.kicker.setText(f"STEP {pos + 1} OF {total}  ·  {self.label.upper()}")
        self.back.setVisible(not (setup and self.index == 1))
        self.focus_first()

    def focus_first(self) -> None:
        pass

    def validate(self) -> bool:
        return True

    def answers(self) -> dict:
        return {}

    def load(self, answers: dict) -> None:
        pass

    def show_server_error(self, code: str, message: str) -> None:
        self.show_message(message)


# ====================================================================== 1. account
class AccountStep(StepPage):
    index, label = 0, "Your account"

    def __init__(self, win):
        super().__init__(win, "Create your EV account",
                         "Use your Gmail. It signs you in and keeps your data apart from everyone else's on this PC.")
        self.google_btn = self.nav(W.make_button("Continue with Google", "", self._google))
        self.google_note = W.make_label("", "ok")
        self.google_note.setVisible(False)
        self.other = self.nav(W.make_button("Use a different account", "link", lambda: win.start_register(keep=True)))
        self.other.setVisible(False)
        self.body.addWidget(self.google_btn)
        self.body.addWidget(self.google_note)
        self.body.addWidget(self.other, 0, Qt.AlignLeft)
        self.name = QLineEdit()
        self.name.setPlaceholderText("Your full name")
        self.name.setMaxLength(po.NAME_MAX)
        self.f_name = W.Field("Full name", self.name)
        self.email = QLineEdit()
        self.email.setPlaceholderText("name@gmail.com")
        self.email.setMaxLength(254)
        self.f_email = W.Field("Gmail", self.email)
        self.pw = W.PasswordField("Choose a password")
        self.f_pw = W.Field("Password", self.pw)
        self.strength = W.StrengthBar()
        self.pw2 = W.PasswordField("Repeat your password")
        self.f_pw2 = W.Field("Repeat password", self.pw2)
        self.pw_note = W.make_label("", "hint")
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)
        grid.addWidget(self.f_name, 0, 0)
        grid.addWidget(self.f_email, 0, 1)
        col = QVBoxLayout()
        col.setSpacing(4)
        col.addWidget(self.f_pw)
        col.addWidget(self.strength)
        grid.addLayout(col, 1, 0)
        grid.addWidget(self.f_pw2, 1, 1)
        self.body.addLayout(grid)
        self.body.addWidget(self.pw_note)
        self.body.addStretch(1)
        self.email.editingFinished.connect(self._check_email)
        self.pw.textChanged.connect(self._pw_changed)
        for box in (self.name, self.email):
            box.returnPressed.connect(self.submit)
        self.pw.returnPressed.connect(self.submit)
        self.pw2.returnPressed.connect(self.submit)

    def focus_first(self) -> None:
        self.focus_soon(self.name if not self.name.text().strip() else self.pw.line)

    def _google(self) -> None:
        self.start_google(lambda ident: self.win.google_continue(self, ident, None))

    def _check_email(self) -> None:
        if self.email.isReadOnly() or not self.email.text().strip():
            return
        self.f_email.set_error(self.win.flow.check_email(self.email.text()))

    def _pw_changed(self, text: str) -> None:
        score, word = passwords.strength(text)
        self.strength.set_strength(score, word if text else "")
        if not text:
            self.pw_note.setText(self._optional_note())
            return
        problem = self.win.flow.check_password(self.email.text(), self.name.text(), text)
        self.pw_note.setText(problem or "Looks good.")

    def _optional_note(self) -> str:
        if self.win.identity:
            return ("A password is optional with Google. Add one to also sign in without Google and to turn on the "
                    "encrypted cloud backup.")
        return "At least 8 characters. Mix letters, numbers or symbols."

    def set_identity(self, identity: dict) -> None:
        """Called when someone arrives from 'Continue with Google' (or leaves that choice)."""
        if identity:
            self.email.setText(str(identity.get("email") or ""))
            self.email.setReadOnly(True)
            if not self.name.text().strip():
                self.name.setText(str(identity.get("name") or "")[:po.NAME_MAX])
            self.google_btn.setVisible(False)
            self.google_note.setText("Signed in with Google as " + str(identity.get("email") or ""))
            self.google_note.setVisible(True)
            self.other.setVisible(True)
            self.f_pw.set_caption("Password (optional)")
            self.f_pw2.set_caption("Repeat password (optional)")
        else:
            self.email.setReadOnly(False)
            self.google_btn.setVisible(True)
            self.google_note.setVisible(False)
            self.other.setVisible(False)
            self.f_pw.set_caption("Password")
            self.f_pw2.set_caption("Repeat password")
        self.pw_note.setText(self._optional_note())

    def reset_form(self) -> None:
        for box in (self.name, self.email):
            box.clear()
        self.pw.clear()
        self.pw2.clear()
        for field in (self.f_name, self.f_email, self.f_pw, self.f_pw2):
            field.clear_error()

    def values(self):
        return " ".join(self.name.text().split()), self.email.text().strip(), (self.pw.text() or None)

    def validate(self) -> bool:
        for field in (self.f_name, self.f_email, self.f_pw, self.f_pw2):
            field.clear_error()
        self.clear_message()
        flow = self.win.flow
        name, email, pw = self.values()
        pw2 = self.pw2.text()
        ok = True
        if len(name) < 2:
            self.f_name.set_error("Enter your full name.")
            ok = False
        problem = flow.check_email(email)
        if problem:
            self.f_email.set_error(problem)
            ok = False
        if self.win.identity and not pw and not pw2:
            return ok                                              # Google only: a password can be added later
        problem = flow.check_password(email, name, pw or "")
        if problem:
            self.f_pw.set_error(problem)
            ok = False
        elif (pw or "") != pw2:
            self.f_pw2.set_error("The two passwords don't match.")
            ok = False
        return ok

    def show_server_error(self, code: str, message: str) -> None:
        field = {"email": self.f_email, "exists": self.f_email, "unverified": self.f_email, "name": self.f_name,
                 "password": self.f_pw}.get(code)
        if field is not None:
            field.set_error(message)
        else:
            self.show_message(message)


# ====================================================================== 2. about you
class AboutStep(StepPage):
    index, label = 1, "About you"

    def __init__(self, win):
        super().__init__(win, "Tell EV about you",
                         "Only what you want EV to use. You can change any of it later in Settings.")
        self.avatar = W.Avatar(92)
        self.photo_btn = self.nav(W.make_button("Choose a photo…", "", self._pick))
        self.photo_clear = self.nav(W.make_button("Remove photo", "link", self._clear_photo))
        self.photo_clear.setVisible(False)
        self.photo_msg = W.make_label("", "err")
        self.photo_msg.setVisible(False)
        self.nick = QLineEdit()
        self.nick.setPlaceholderText("What should EV call you?")
        self.nick.setMaxLength(po.NICKNAME_MAX)
        self.f_nick = W.Field("Nickname (optional)", self.nick)
        side = QVBoxLayout()
        side.setSpacing(4)
        side.addWidget(self.photo_btn, 0, Qt.AlignLeft)
        side.addWidget(self.photo_clear, 0, Qt.AlignLeft)
        side.addWidget(self.photo_msg)
        top = QHBoxLayout()
        top.setSpacing(16)
        top.addWidget(self.avatar, 0, Qt.AlignTop)
        top.addLayout(side)
        top.addWidget(self.f_nick, 1)
        self.body.addLayout(top)
        self.age = W.make_combo([("Choose…", "")] + [(a, a) for a in po.AGE_RANGES])
        self.country = W.make_combo([("Choose…", "")] + [(c, c) for c in po.COUNTRIES])
        self.language = W.make_combo([(name, code) for code, name, _v in po.LANGUAGES], "en")
        self.tz = W.make_combo([(po.tz_label(iana), iana) for iana, _c, _o in po.TIMEZONES])
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)
        grid.addWidget(W.Field("Age range", self.age), 0, 0)
        grid.addWidget(W.Field("Country", self.country), 0, 1)
        grid.addWidget(W.Field("Language", self.language), 1, 0)
        grid.addWidget(W.Field("Time zone", self.tz), 1, 1)
        self.body.addLayout(grid)
        # height and weight: only with a clear yes
        card = QFrame()
        card.setObjectName("card")
        inner = QVBoxLayout(card)
        inner.setContentsMargins(18, 14, 18, 14)
        inner.setSpacing(10)
        inner.addWidget(W.make_label("Height and weight (optional)", "h2"))
        inner.addWidget(W.make_label("EV can use these for health, fitness and Baymax answers. They stay on this PC, and in "
                                     "your encrypted backup if you turn that on. Leave this off and EV never asks.", "hint"))
        self.body_ok = W.Switch("Let EV use my height and weight")
        self.body_ok.toggled.connect(self._body_toggled)
        inner.addWidget(self.body_ok)
        self.units = W.make_combo([("Metric (cm, kg)", "metric"), ("Imperial (ft/in, lb)", "imperial")], "metric")
        self.units.currentIndexChanged.connect(self._units_changed)
        self._units = "metric"
        self.h_main = QLineEdit()
        self.h_in = QLineEdit()
        self.h_in.setPlaceholderText("in")
        self.weight = QLineEdit()
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(W.Field("Units", self.units), 1)
        hbox = QHBoxLayout()
        hbox.setSpacing(6)
        hbox.addWidget(self.h_main)
        hbox.addWidget(self.h_in)
        hold = QFrame()
        hold.setLayout(hbox)
        self.f_height = W.Field("Height", hold)
        self.f_weight = W.Field("Weight", self.weight)
        row.addWidget(self.f_height, 1)
        row.addWidget(self.f_weight, 1)
        inner.addLayout(row)
        self.body_err = W.make_label("", "err")
        self.body_err.setVisible(False)
        inner.addWidget(self.body_err)
        self.body.addWidget(card)
        self.body.addStretch(1)
        self._body_toggled(False)
        self._show_units()
        self.nick.returnPressed.connect(self.submit)

    # -- photo
    def _pick(self) -> None:
        path, _f = QFileDialog.getOpenFileName(self, "Choose a profile picture", "",
                                               "Pictures (*.png *.jpg *.jpeg *.bmp *.webp)")
        if not path:
            return
        png, image = W.square_png(path)
        if png is None:
            self.photo_msg.setText(str(image))
            self.photo_msg.setVisible(True)
            return
        self.photo_msg.setVisible(False)
        self.win.avatar_png = png
        self.avatar.set_image(image)
        self.photo_clear.setVisible(True)

    def _clear_photo(self) -> None:
        self.win.avatar_png = None
        self.avatar.set_image(None)
        self.photo_clear.setVisible(False)

    # -- body details
    def _body_toggled(self, on: bool) -> None:
        for box in (self.h_main, self.h_in, self.weight, self.units):
            box.setEnabled(bool(on))

    def _show_units(self, height_cm=None, weight_kg=None) -> None:
        imperial = self._units == "imperial"
        self.h_in.setVisible(imperial)
        self.h_main.setPlaceholderText("ft" if imperial else "cm")
        self.weight.setPlaceholderText("lb" if imperial else "kg")
        if height_cm is None:
            self.h_main.clear()
            self.h_in.clear()
        elif imperial:
            inches = height_cm / 2.54
            self.h_main.setText(str(int(inches // 12)))
            self.h_in.setText(f"{inches % 12:.0f}")
        else:
            self.h_main.setText(f"{height_cm:g}")
        if weight_kg is None:
            self.weight.clear()
        else:
            self.weight.setText(f"{weight_kg / 0.45359237:.0f}" if imperial else f"{weight_kg:g}")

    def _height_cm(self, units: str):
        if units == "imperial":
            feet = W.parse_number(self.h_main.text())
            if feet is None:
                return None
            return round((feet * 12 + (W.parse_number(self.h_in.text()) or 0.0)) * 2.54, 1)
        value = W.parse_number(self.h_main.text())
        return None if value is None else round(value, 1)

    def _weight_kg(self, units: str):
        value = W.parse_number(self.weight.text())
        if value is None:
            return None
        return round(value * 0.45359237, 1) if units == "imperial" else round(value, 1)

    def _units_changed(self, _index: int) -> None:
        old = self._units
        height, weight = self._height_cm(old), self._weight_kg(old)
        self._units = str(self.units.currentData() or "metric")
        self._show_units(height, weight)

    # -- the step
    def person_name(self) -> str:
        acct = self.win.account
        return acct.full_name if (self.win.mode == "setup" and acct is not None) else self.win.pages["reg1"].name.text()

    def on_show(self) -> None:
        super().on_show()
        if self.win.avatar_png is None:
            self.avatar.set_initials(self.person_name())

    def focus_first(self) -> None:
        self.focus_soon(self.nick)

    def language_code(self) -> str:
        return str(self.language.currentData() or "en")

    def consent_body(self) -> bool:
        return bool(self.body_ok.isChecked())

    @staticmethod
    def _guess_country() -> str:
        try:
            from PySide6.QtCore import QLocale
            loc = QLocale.system()
            name = loc.territoryToString(loc.territory()) if hasattr(loc, "territoryToString") else \
                QLocale.countryToString(loc.country())
        except Exception:                                          # noqa: BLE001
            return ""
        return name if name in po.COUNTRIES else ""

    def load(self, answers: dict) -> None:
        a = answers or {}
        self.nick.setText(str(a.get("nickname") or ""))
        W.select_data(self.age, a.get("age_range") or "")
        W.select_data(self.country, a.get("country") or self._guess_country())
        W.select_data(self.language, a.get("language") or "en")
        W.select_data(self.tz, a.get("timezone") or po.local_timezone())
        units = a.get("units") if a.get("units") in ("metric", "imperial") else "metric"
        W.select_data(self.units, units)
        self._units = units
        height, weight = a.get("height_cm"), a.get("weight_kg")
        self.body_ok.setChecked(bool(height or weight))
        self._show_units(height, weight)

    def validate(self) -> bool:
        self.body_err.setVisible(False)
        if not self.body_ok.isChecked():
            return True
        units = self._units
        problem = ""
        height, weight = self._height_cm(units), self._weight_kg(units)
        lo, hi = po.HEIGHT_CM
        if self.h_main.text().strip() and height is None:
            problem = "Enter your height as a number."
        elif height is not None and not (lo <= height <= hi):
            problem = f"That height doesn't look right. It should be between {lo} and {hi} cm."
        wlo, whi = po.WEIGHT_KG
        if not problem and self.weight.text().strip() and weight is None:
            problem = "Enter your weight as a number."
        elif not problem and weight is not None and not (wlo <= weight <= whi):
            problem = f"That weight doesn't look right. It should be between {wlo} and {whi} kg."
        if problem:
            self.body_err.setText(problem)
            self.body_err.setVisible(True)
            return False
        return True

    def answers(self) -> dict:
        out = {"nickname": " ".join(self.nick.text().split()), "age_range": self.age.currentData() or "",
               "country": self.country.currentData() or "", "language": self.language_code(),
               "timezone": self.tz.currentData() or "", "units": self._units}
        if self.body_ok.isChecked():
            height, weight = self._height_cm(self._units), self._weight_kg(self._units)
            if height is not None:
                out["height_cm"] = height
            if weight is not None:
                out["weight_kg"] = weight
        return out


# ====================================================================== 3. your EV
class EvStep(StepPage):
    index, label = 2, "Your EV"

    def __init__(self, win):
        super().__init__(win, "Make EV yours", "How EV sounds, looks and answers. Change it any time in Settings.")
        self._voice_lang = None
        self.voice_on = W.Switch("Let EV talk back (voice replies)")
        self.voice_on.setChecked(True)
        self.voice = W.make_combo([])
        self.voice_on.toggled.connect(self.voice.setEnabled)
        self.body.addWidget(_caption("Voice"))
        self.body.addWidget(self.voice_on)
        self.body.addWidget(W.Field("EV's voice", self.voice))
        self.body.addWidget(_caption("Look"))
        self.theme_group = QButtonGroup(self)
        self.themes: dict = {}
        row = QHBoxLayout()
        row.setSpacing(8)
        for key, label in (("dark", "Dark"), ("light", "Light")):
            chip = W.make_chip(label, key == "dark")
            self.theme_group.addButton(chip)
            self.themes[key] = chip
            row.addWidget(chip)
        row.addStretch(1)
        self.body.addLayout(row)
        self.body.addWidget(_caption("Personality"))
        from core.personality import PERSONALITIES
        self.pers_group = QButtonGroup(self)
        self.pers: dict = {}
        row = QHBoxLayout()
        row.setSpacing(8)
        for key in ("default", "professional", "friendly", "humorous"):
            if key in PERSONALITIES:
                chip = W.make_chip(PERSONALITIES[key][0], key == "default")
                self.pers_group.addButton(chip)
                self.pers[key] = chip
                row.addWidget(chip)
        row.addStretch(1)
        self.body.addLayout(row)
        self.body.addWidget(_caption("How should EV answer?"))
        self.style_group = QButtonGroup(self)
        self.styles: dict = {}
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        for i, (key, label, desc) in enumerate(po.RESPONSE_STYLES):
            card = W.ChoiceCard(label, desc)
            card.setChecked(key == "conversational")
            self.style_group.addButton(card)
            self.styles[key] = card
            grid.addWidget(card, i // 2, i % 2)
        self.body.addLayout(grid)
        self.body.addWidget(_caption("What will you use EV for?"))
        self.interest_chips: dict = {}
        flow = QHBoxLayout()
        flow.setSpacing(8)
        for key, label, _b in po.INTERESTS:
            chip = W.make_chip(label)
            self.interest_chips[key] = chip
            flow.addWidget(chip)
        flow.addStretch(1)
        self.body.addLayout(flow)
        self.body.addWidget(W.make_label("This makes the matching buttons on the home screen larger.", "hint"))
        self.body.addStretch(1)
        self.refresh_voices("en")

    def refresh_voices(self, lang: str, prefer=None) -> None:
        keep = prefer if prefer is not None else (self.voice.currentData() if self.voice.count() else None)
        self.voice.clear()
        if lang in ("", "en"):
            self.voice.addItem("EV's usual voice", "")
        for voice_id, label in personalise.voices_for(lang):
            self.voice.addItem(label, voice_id)
        if keep is None or not W.select_data(self.voice, keep):
            self.voice.setCurrentIndex(0)
        self._voice_lang = lang

    def on_show(self) -> None:
        super().on_show()
        lang = self.win.pages["reg2"].language_code()
        if lang != self._voice_lang:
            self.refresh_voices(lang)

    def load(self, answers: dict) -> None:
        a = answers or {}
        self.voice_on.setChecked(bool(a.get("voice_on", True)))
        self.refresh_voices(str(a.get("language") or "en"), prefer=str(a.get("voice") or ""))
        self.voice.setEnabled(self.voice_on.isChecked())
        for group, key in ((self.themes, a.get("theme")), (self.pers, a.get("personality")),
                           (self.styles, a.get("response_style"))):
            if key in group:
                group[key].setChecked(True)
        chosen = set(a.get("interests") or ())
        for key, chip in self.interest_chips.items():
            chip.setChecked(key in chosen)

    def answers(self) -> dict:
        def picked(group: dict, fallback: str) -> str:
            return next((k for k, b in group.items() if b.isChecked()), fallback)
        return {"voice_on": self.voice_on.isChecked(), "voice": str(self.voice.currentData() or ""),
                "theme": picked(self.themes, "dark"), "personality": picked(self.pers, "default"),
                "response_style": picked(self.styles, "conversational"),
                "interests": [k for k, c in self.interest_chips.items() if c.isChecked()]}


# ====================================================================== 4. start-up and alerts
class StartupStep(StepPage):
    index, label = 3, "Start-up & alerts"

    def __init__(self, win):
        super().__init__(win, "How should EV start?", "And what may it tell you about. You can change all of this later.")
        self.start: dict = {}
        self.notify: dict = {}
        self.body.addWidget(_caption("When EV starts"))
        for key, text in (("with_windows", "Start EV when Windows starts"), ("in_tray", "Start hidden in the system tray"),
                          ("briefing", "Give me a short briefing when EV starts")):
            self.start[key] = W.Switch(text)
            self.body.addWidget(self.start[key])
        self.body.addWidget(_caption("Alerts"))
        for key, text in (("care", "Gentle wellbeing reminders (Baymax)"), ("device", "USB and battery alerts"),
                          ("updates", "Tell me when an update is ready")):
            self.notify[key] = W.Switch(text)
            self.body.addWidget(self.notify[key])
        self.body.addStretch(1)

    def load(self, answers: dict) -> None:
        a = answers or {}
        for key, box in self.start.items():
            box.setChecked(bool((a.get("startup") or {}).get(key)))
        for key, box in self.notify.items():
            box.setChecked(bool((a.get("notify") or {}).get(key, True)))

    def answers(self) -> dict:
        return {"startup": {k: b.isChecked() for k, b in self.start.items()},
                "notify": {k: b.isChecked() for k, b in self.notify.items()}}


# ====================================================================== 5. privacy
class PrivacyStep(StepPage):
    index, label = 4, "Privacy"

    def __init__(self, win):
        super().__init__(win, "Your data, your call", "Read, agree, and EV is ready.")
        card = QFrame()
        card.setObjectName("card")
        inner = QVBoxLayout(card)
        inner.setContentsMargins(18, 14, 18, 14)
        inner.setSpacing(6)
        for line in ("Your name, Gmail and choices are kept in an account file on this PC.",
                     "Your password is never stored. Only a salted, slow scrambled copy is, so the file can't reveal it.",
                     "Height and weight are kept only if you said yes. Delete everything any time in "
                     "Settings > Your EV account."):
            inner.addWidget(W.make_label(line, "sub"))
        self.body.addWidget(card)
        self.terms = W.Check("I agree to the Terms of Service")
        self.privacy = W.Check("I agree to the Privacy Policy")
        for check, url in ((self.terms, TERMS_URL), (self.privacy, PRIVACY_URL)):
            row = QHBoxLayout()
            row.addWidget(check, 1)
            row.addWidget(self.nav(W.make_button("Read", "link", lambda u=url: _open(u))))
            self.body.addLayout(row)
        self.cloud = W.Switch("Back up my profile and settings to the cloud")
        self.cloud_note = W.make_label("", "hint")
        self.stay = W.make_combo(STAY_CHOICES, "7")
        self.f_stay = W.Field("Staying signed in", self.stay)
        self.body.addWidget(self.cloud)
        self.body.addWidget(self.cloud_note)
        self.body.addWidget(self.f_stay)
        self.body.addStretch(1)

    def on_show(self) -> None:
        super().on_show()
        setup = self.win.mode == "setup"
        self.set_primary_text("Finish setup" if setup else "Create my EV")
        for widget in (self.cloud, self.cloud_note, self.f_stay):
            widget.setVisible(not setup)
        if setup:
            return
        has_password = bool(self.win.pages["reg1"].values()[2])
        self.cloud.setEnabled(has_password)
        if has_password:
            self.cloud_note.setText("It is locked with your password, so only you can read it. It lets you sign in on "
                                    "another PC and find EV as you left it.")
            if not getattr(self, "_cloud_touched", False):
                self.cloud.setChecked(True)
        else:
            self.cloud.setChecked(False)
            self.cloud_note.setText("Add a password in Settings > Your EV account to turn on the encrypted backup.")

    def cloud_on(self) -> bool:
        return bool(self.cloud.isEnabled() and self.cloud.isChecked())

    def stay_value(self) -> str:
        return str(self.stay.currentData() or "7")

    def consent(self) -> dict:
        return {"terms": self.terms.isChecked(), "privacy": self.privacy.isChecked(),
                "body_data": self.win.pages["reg2"].consent_body()}

    def validate(self) -> bool:
        self.clear_message()
        if not (self.terms.isChecked() and self.privacy.isChecked()):
            self.show_message("Please accept the Terms and the Privacy Policy to continue.")
            return False
        return True
