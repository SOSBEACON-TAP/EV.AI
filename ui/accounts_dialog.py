"""
ui/accounts_dialog.py
-----------------------
Settings -> "AI, email & voice": change the AI provider and API key, the
email account EV.AI sends from (Outlook, Gmail, or any SMTP provider), and
a few voice options — all without hand-editing the .env file. Saving
writes to .env (core/env_file.py keeps your comments and other settings
untouched).

config.Config reads the environment once at startup, so a restart is
needed to apply changes; after saving, this offers one.

Secrets (API key, app password) are never shown back: the fields start
empty with a "saved" placeholder, and leaving one empty keeps what's
already stored.
"""

import os
import smtplib
import subprocess
import sys
import urllib.error
import urllib.request
from email.mime.text import MIMEText

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from config import settings, APP_ROOT, KEYLESS_PROVIDERS
from core.env_file import update_env, read_value
from core import user_prefs
from ui.wrapcheck import WrapCheckBox
from ui.theme import dialog_stylesheet

_PROVIDERS = [
    ("EV free AI (no key needed)", "ev_free", "openai/gpt-oss-120b"),
    ("Offline on this PC (Ollama, no key)", "local", "llama3.2"),
    ("Anthropic (Claude)", "anthropic", "claude-sonnet-4-6"),
    ("Google Gemini", "gemini", "gemini-3.8-flash"),
    ("Groq", "groq", "openai/gpt-oss-120b"),
    ("OpenAI (ChatGPT)", "openai", "gpt-4o"),
    ("OpenRouter (many models)", "openrouter", "openai/gpt-4o"),
    ("DeepSeek", "deepseek", "deepseek-chat"),
    ("Mistral", "mistral", "mistral-large-latest"),
    ("xAI (Grok)", "xai", "grok-4"),
    ("Custom (OpenAI-compatible / Ollama)", "custom", ""),
]

# label, host, port
_EMAIL_SERVICES = [
    ("Outlook / Microsoft 365", "smtp-mail.outlook.com", "587"),
    ("Gmail", "smtp.gmail.com", "465"),
    ("Other (enter host and port)", "", ""),
]


class _TaskWorker(QThread):
    """Runs a blocking check (network/SMTP) off the GUI thread."""
    done = Signal(bool, str)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self._fn = fn

    def run(self) -> None:
        try:
            ok, message = self._fn()
        except Exception as e:
            ok, message = False, f"{type(e).__name__}: {e}"
        self.done.emit(ok, message)


class _PullWorker(QThread):
    """Downloads the offline AI model through Ollama without blocking the window."""
    progress = Signal(int, str)
    done = Signal(bool, str)

    def __init__(self, model: str, parent=None):
        super().__init__(parent)
        self._model = model
        self._stop = False

    def stop(self) -> None:
        self._stop = True

    def run(self) -> None:
        from core import local_ai
        try:
            ok, msg = local_ai.pull(self._model, lambda pct, text: self.progress.emit(pct, text), lambda: self._stop)
        except Exception as e:                                     # noqa: BLE001
            ok, msg = False, f"{type(e).__name__}: {e}"
        self.done.emit(ok, msg)


def _check_keyless(provider: str) -> tuple[bool, str]:
    """Tests EV's free AI server or the offline AI on this PC (neither uses a key)."""
    if provider == "local":
        from core import local_ai
        have = local_ai.models()
        if have is None:
            return False, ("Ollama isn't running. Install it from ollama.com/download (or start it), then press "
                           "'Download the offline AI' below.")
        if not have:
            return False, "Ollama runs, but no model is downloaded yet. Press 'Download the offline AI'."
        return True, "The offline AI is ready: " + ", ".join(have[:3])
    from core.brain import Brain
    from config import OPENAI_COMPATIBLE
    try:
        import openai
        b = Brain(provider="ev_free", model=OPENAI_COMPATIBLE["ev_free"][1])
        b._sdk()                                                   # puts the sign-in token on the client
        b._client.chat.completions.create(model=b.model, messages=[{"role": "user", "content": "Say OK."}], max_tokens=5)
        return True, "EV's free AI works."
    except openai.AuthenticationError:
        return False, "The free AI didn't accept the sign-in. Sign in to your EV account again."
    except openai.RateLimitError:
        return False, "Today's free messages are used up. Try again tomorrow, or set up the offline AI."
    except openai.APIConnectionError:
        return False, "Couldn't reach the free AI. Check your internet, or set up the offline AI."
    except openai.NotFoundError:
        return False, "The free AI server isn't set up yet (the ai-chat function is missing)."
    except openai.APIStatusError as e:
        return False, f"The free AI returned an error ({e.status_code})."


_KEY_CHECK_URLS = {
    "anthropic": ("https://api.anthropic.com/v1/models",
                  lambda key: {"x-api-key": key, "anthropic-version": "2023-06-01"}),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/models",
               lambda key: {"x-goog-api-key": key}),
    "groq": ("https://api.groq.com/openai/v1/models",
             lambda key: {"Authorization": f"Bearer {key}"}),
}
for _p, _base in {
    "openai": "https://api.openai.com/v1", "openrouter": "https://openrouter.ai/api/v1",
    "deepseek": "https://api.deepseek.com", "mistral": "https://api.mistral.ai/v1",
    "xai": "https://api.x.ai/v1",
}.items():
    _KEY_CHECK_URLS[_p] = (_base + "/models", lambda key: {"Authorization": f"Bearer {key}"})


def _check_api_key(provider: str, key: str, base_url: str = "") -> tuple[bool, str]:
    if provider == "custom":
        base = (base_url or "").rstrip("/")
        if not base:
            return False, "Enter the server address (base URL) first."
        url, make_headers = base + "/models", (lambda key: {"Authorization": f"Bearer {key}"})
    else:
        url, make_headers = _KEY_CHECK_URLS[provider]
    headers = make_headers(key)
    headers["User-Agent"] = "EV.AI"
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            if response.status == 200:
                return True, "That API key works."
            return False, f"Unexpected response ({response.status})."
    except urllib.error.HTTPError as e:
        if e.code in (400, 401, 403):
            return False, "The provider rejected that key — double-check it and the provider."
        return False, f"The provider returned an error ({e.code})."
    except OSError as e:
        return False, f"Couldn't reach the provider — check your internet. ({e})"


def _send_test_email(host: str, port: int, address: str, password: str) -> tuple[bool, str]:
    message = MIMEText("This is a test email from EV.AI. Your email settings work.")
    message["Subject"] = "EV.AI test email"
    message["From"] = address
    message["To"] = address
    try:
        if port == 465:
            server = smtplib.SMTP_SSL(host, port, timeout=15)
        else:
            server = smtplib.SMTP(host, port, timeout=15)
            server.starttls()
        try:
            server.login(address, password)
            server.send_message(message)
        finally:
            try:
                server.quit()
            except smtplib.SMTPException:
                pass
    except smtplib.SMTPAuthenticationError as e:
        reply = e.smtp_error.decode("utf-8", "replace") if isinstance(e.smtp_error, bytes) else str(e.smtp_error)
        hint = "Check the address and the app password."
        if "5.7.139" in reply or "basic auth" in reply.lower() or "SmtpClientAuthentication" in reply:
            hint = ("Microsoft has turned off password sign-in for SMTP on this account — "
                    "use a Gmail address + Gmail app password instead.")
        elif host.endswith("gmail.com"):
            hint = "Gmail needs 2-Step Verification on, and a 16-letter app password (not your normal password)."
        return False, f"Login rejected ({e.smtp_code}). {hint}\n\nServer said: {reply[:300]}"
    except (smtplib.SMTPException, OSError) as e:
        return False, f"Couldn't send: {e}"
    return True, f"Sent! Check the inbox of {address}."


def _section(text: str) -> QLabel:
    label = QLabel(text)
    label.setProperty("role", "section")
    return label


def _note(text: str) -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    label.setProperty("role", "sub")
    return label


def _divider() -> QFrame:
    line = QFrame()
    line.setFrameShape(QFrame.HLine)
    line.setStyleSheet("background: rgba(128,150,180,60); max-height: 1px; border: none;")
    return line


def _secret_field(has_saved: bool) -> QLineEdit:
    field = QLineEdit()
    field.setEchoMode(QLineEdit.Password)
    field.setPlaceholderText("saved — leave blank to keep it" if has_saved else "not set")
    return field


class AccountsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"{settings.APP_NAME} — AI provider & API key")
        self.setFixedWidth(420)
        self.setMaximumHeight(640)
        self.setStyleSheet(dialog_stylesheet(user_prefs.get("theme")))

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 16)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.horizontalScrollBar().valueChanged.connect(lambda _v, _b=scroll.horizontalScrollBar(): _b.setValue(0))   # never sideways
        body = QWidget()
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)

        root = QVBoxLayout(body)
        root.setContentsMargins(20, 18, 20, 8)
        root.setSpacing(8)

        # -- AI ------------------------------------------------------------
        root.addWidget(_section("AI PROVIDER"))
        self._provider = QComboBox()
        current_provider = (settings.AI_PROVIDER or "anthropic").lower()
        if not settings.AI_API_KEY and current_provider not in KEYLESS_PROVIDERS:
            current_provider = "ev_free"                       # no key anywhere: EV uses its free AI
        for label, value, _default_model in _PROVIDERS:
            self._provider.addItem(label, value)
        index = self._provider.findData(current_provider)
        self._provider.setCurrentIndex(max(index, 0))
        self._initial_provider = self._provider.currentData()
        root.addWidget(self._provider)

        self._key_label = QLabel("API key")
        root.addWidget(self._key_label)
        self._api_key = _secret_field(bool(settings.AI_API_KEY))
        root.addWidget(self._api_key)

        # Offline AI (Ollama) setup: shown when "Offline on this PC" is chosen
        self._offline_box = QWidget()
        ob = QVBoxLayout(self._offline_box)
        ob.setContentsMargins(0, 0, 0, 0)
        self._offline_status = QLabel("")
        self._offline_status.setWordWrap(True)
        ob.addWidget(self._offline_status)
        self._get_ollama_btn = QPushButton("1. Get Ollama (opens ollama.com)")
        self._get_ollama_btn.clicked.connect(self._on_get_ollama)
        ob.addWidget(self._get_ollama_btn)
        self._pull_btn = QPushButton("2. Download the offline AI")
        self._pull_btn.clicked.connect(self._on_pull_model)
        ob.addWidget(self._pull_btn)
        root.addWidget(self._offline_box)
        self._free_note = QLabel("")
        self._free_note.setWordWrap(True)
        root.addWidget(self._free_note)

        fb_note = QLabel("BACKUP AI (optional): if the main AI hits its rate limit or a request is too big for its plan, EV uses this other AI "
                         "for a few minutes, then goes back to the main one.")
        fb_note.setWordWrap(True)
        root.addWidget(fb_note)
        self._fb_provider = QComboBox()
        self._fb_provider.addItem("No backup AI", "")
        for label, value, _m in _PROVIDERS:
            if value != "custom" and value not in KEYLESS_PROVIDERS:
                self._fb_provider.addItem(label, value)
        self._fb_provider.setCurrentIndex(max(self._fb_provider.findData((os.getenv("AI_FALLBACK_PROVIDER") or "").lower()), 0))
        root.addWidget(self._fb_provider)
        self._fb_key = _secret_field(bool(os.getenv("AI_FALLBACK_KEY")))
        self._fb_key.setPlaceholderText("backup AI key — saved, leave blank to keep it" if os.getenv("AI_FALLBACK_KEY")
                                        else "backup AI key")
        root.addWidget(self._fb_key)
        self._fb_model = QLineEdit(os.getenv("AI_FALLBACK_MODEL", ""))
        self._fb_model.setPlaceholderText("backup model (leave empty for the default)")
        root.addWidget(self._fb_model)

        root.addWidget(QLabel("Model"))
        self._model = QLineEdit(settings.AI_MODEL)
        root.addWidget(self._model)
        self._base_url_label = QLabel("Server address (base URL)")
        self._base_url = QLineEdit(settings.AI_BASE_URL)
        self._base_url.setPlaceholderText("http://localhost:11434/v1")
        root.addWidget(self._base_url_label)
        root.addWidget(self._base_url)
        self._provider.currentIndexChanged.connect(self._on_provider_changed)
        self._update_base_url_visibility()
        root.addWidget(_note(
            "Changing provider fills in that provider's default model, and "
            "needs that provider's API key."
        ))
        self._check_key_btn = QPushButton("Check")
        self._check_key_btn.clicked.connect(self._on_check_key)
        root.addWidget(self._check_key_btn)

        # Email, Google and Voice are no longer shown here (removed on request); they are still built, into a layout nobody
        # sees, so saving keeps their current values.
        self._unseen = QWidget()
        root = QVBoxLayout(self._unseen)

        # -- Email ---------------------------------------------------------
        root.addWidget(_section("EMAIL ACCOUNT (for sending email)"))
        self._service = QComboBox()
        for label, _host, _port in _EMAIL_SERVICES:
            self._service.addItem(label)
        self._service.setCurrentIndex(self._guess_service())
        self._service.currentIndexChanged.connect(self._on_service_changed)
        root.addWidget(self._service)

        root.addWidget(QLabel("Email address (your Outlook ID)"))
        self._email = QLineEdit(settings.EMAIL_ADDRESS)
        self._email.setPlaceholderText("you@outlook.com")
        root.addWidget(self._email)

        root.addWidget(QLabel("App password"))
        self._email_password = _secret_field(bool(settings.EMAIL_APP_PASSWORD))
        root.addWidget(self._email_password)

        host_row = QHBoxLayout()
        self._host = QLineEdit(settings.EMAIL_SMTP_HOST)
        self._port = QLineEdit(str(settings.EMAIL_SMTP_PORT))
        self._port.setFixedWidth(70)
        host_row.addWidget(self._host, 1)
        host_row.addWidget(self._port)
        root.addLayout(host_row)
        self._on_service_changed()  # lock/unlock the host+port boxes
        root.addWidget(_note(
            "Use an app password, not your normal account password. For "
            "Outlook: account.microsoft.com -> Security -> Advanced security "
            "options -> App passwords."
        ))

        self._test_email_btn = QPushButton("Send a test email to myself")
        self._test_email_btn.clicked.connect(self._on_test_email)
        root.addWidget(self._test_email_btn)

        self._relay_ok = WrapCheckBox("Use EV's shared mail service when I have not set up my own email (no password needed)")
        self._relay_ok.setChecked(user_prefs.get("mail_relay_ok"))
        self._relay_ok.toggled.connect(lambda on: user_prefs.set_value("mail_relay_ok", on))
        root.addWidget(self._relay_ok)
        root.addWidget(_note(
            "With this on, EV sends your emails (including scheduled ones and the parent report) through EV's own mailbox. That mailbox "
            "keeps a copy of each message in its Sent folder and limits how many each person can send per day. Your own account above "
            "always wins when it is filled in. Leave this off if the messages are private."))
        root.addWidget(QLabel("Mail service address (leave blank for the built-in one)"))
        self._relay_url = QLineEdit(user_prefs.get("mail_relay_url"))
        self._relay_url.setPlaceholderText("https://script.google.com/macros/s/.../exec")
        self._relay_url.editingFinished.connect(lambda: user_prefs.set_value("mail_relay_url", self._relay_url.text().strip()))
        root.addWidget(self._relay_url)

        root.addWidget(_divider())

        # -- Google --------------------------------------------------------
        from core import google_account
        root.addWidget(_section("GOOGLE (Calendar and Contacts)"))
        self._g_status = QLabel(google_account.status())
        self._g_status.setWordWrap(True)
        root.addWidget(self._g_status)
        cid, csecret = google_account.client_keys()
        self._g_keys = QWidget()
        kl = QVBoxLayout(self._g_keys)
        kl.setContentsMargins(0, 0, 0, 0)
        kl.addWidget(QLabel("Client ID"))
        self._g_id = QLineEdit(cid)
        self._g_id.setPlaceholderText("xxxx.apps.googleusercontent.com")
        kl.addWidget(self._g_id)
        kl.addWidget(QLabel("Client secret"))
        self._g_secret = _secret_field(bool(csecret))
        kl.addWidget(self._g_secret)
        root.addWidget(self._g_keys)
        self._g_keys.setVisible(not google_account.has_builtin_client())     # a built-in key means nothing to paste
        self._g_connect = QPushButton("SIGN IN WITH GOOGLE")
        self._g_connect.clicked.connect(self._on_google_connect)
        self._g_import = QPushButton("IMPORT CONTACTS")
        self._g_import.clicked.connect(self._on_google_import)
        self._g_off = QPushButton("DISCONNECT")
        self._g_off.clicked.connect(self._on_google_disconnect)
        g_row = QVBoxLayout()                       # stacked, so the window never has to be wider than the screen
        g_row.addWidget(self._g_connect)
        g_row2 = QHBoxLayout()
        g_row2.addWidget(self._g_import)
        g_row2.addWidget(self._g_off)
        g_row.addLayout(g_row2)
        root.addLayout(g_row)
        root.addWidget(_note(
            "Press SIGN IN WITH GOOGLE, choose your account on Google's own page, and allow access to your calendar, contacts "
            "(read only) and sending email (send only, EV cannot read your mail). EV never sees your password. The weekly parent "
            "report is sent from this account. DISCONNECT revokes it. If this copy has no Google key built in, the Client ID and "
            "secret boxes appear: see docs/GOOGLE_SETUP.md for the one-time setup."
        ))

        root.addWidget(_divider())

        # -- Voice ---------------------------------------------------------
        root.addWidget(_section("VOICE"))
        root.addWidget(QLabel("Wake word"))
        self._wake = QLineEdit(settings.WAKE_WORD)
        root.addWidget(self._wake)

        root.addWidget(QLabel("Speech engine"))
        self._tts = QComboBox()
        self._tts.addItem("Offline (pyttsx3)", "pyttsx3")
        self._tts.addItem("Natural voice (Edge, needs internet)", "edge")
        self._tts.setCurrentIndex(1 if (settings.TTS_PROVIDER or "").lower() == "edge" else 0)
        root.addWidget(self._tts)

        root.addWidget(QLabel("Edge voice name"))
        self._edge_voice = QLineEdit(settings.EDGE_TTS_VOICE)
        root.addWidget(self._edge_voice)
        self._preview_btn = QPushButton("▶ Preview this voice (without saving)")
        self._preview_btn.clicked.connect(self._on_preview_voice)
        root.addWidget(self._preview_btn)

        # -- buttons -------------------------------------------------------
        buttons = QHBoxLayout()
        buttons.setContentsMargins(20, 0, 20, 0)
        save_btn = QPushButton("Save")
        save_btn.clicked.connect(self._on_save)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        buttons.addWidget(save_btn)
        buttons.addWidget(cancel_btn)
        outer.addLayout(buttons)

    # -- helpers ------------------------------------------------------------
    def _guess_service(self) -> int:
        host = (settings.EMAIL_SMTP_HOST or "").lower()
        for i, (_label, svc_host, _port) in enumerate(_EMAIL_SERVICES):
            if svc_host and svc_host == host:
                return i
        return len(_EMAIL_SERVICES) - 1

    def _update_base_url_visibility(self) -> None:
        keyless = self._provider.currentData() in KEYLESS_PROVIDERS
        self._key_label.setVisible(not keyless)
        self._api_key.setVisible(not keyless)
        local = self._provider.currentData() == "local"
        self._offline_box.setVisible(local)
        self._free_note.setVisible(self._provider.currentData() == "ev_free")
        self._free_note.setText("EV's free AI needs no key. It is shared by everyone, with a daily limit per person "
                                "(sign in to your EV account for the bigger limit). If it is busy or you are offline, "
                                "EV uses the offline AI when you have set it up.")
        if local:
            self._refresh_offline_status()
        show = self._provider.currentData() == "custom"
        self._base_url_label.setVisible(show)
        self._base_url.setVisible(show)

    def _on_provider_changed(self) -> None:
        self._update_base_url_visibility()
        provider = self._provider.currentData()
        for _label, value, default_model in _PROVIDERS:
            if value == provider:
                self._model.setText(default_model)

    def _refresh_offline_status(self) -> None:
        from core import local_ai
        have = local_ai.models()
        if have is None:
            text = ("Ollama is " + ("installed but not running (it starts when you press step 2)." if local_ai.exe()
                                    else "not installed yet. Step 1 opens its download page."))
        elif have:
            text = "Ready. Downloaded: " + ", ".join(have[:3]) + ". Everything works with no internet."
        else:
            text = f"Ollama is running. Step 2 downloads the AI ({local_ai.size_hint(local_ai.DEFAULT_MODEL)}, once)."
        self._offline_status.setText(text)

    def _on_get_ollama(self) -> None:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        from core import local_ai
        QDesktopServices.openUrl(QUrl(local_ai.DOWNLOAD_PAGE))
        QMessageBox.information(self, "Get Ollama",
                                "Install Ollama from the page that just opened (it is free), then come back and press "
                                "'2. Download the offline AI'.")

    def _on_pull_model(self) -> None:
        from core import local_ai
        if getattr(self, "_pull_worker", None) is not None and self._pull_worker.isRunning():
            return
        if not local_ai.exe() and not local_ai.running():
            QMessageBox.warning(self, "Offline AI", "Install Ollama first (step 1).")
            return
        self._pull_btn.setEnabled(False)
        self._pull_worker = _PullWorker(local_ai.DEFAULT_MODEL, self)
        self._pull_worker.progress.connect(lambda pct, text: self._pull_btn.setText(f"Downloading… {pct}%  {text[:24]}"))

        def _done(ok: bool, msg: str) -> None:
            self._pull_btn.setEnabled(True)
            self._pull_btn.setText("2. Download the offline AI")
            self._refresh_offline_status()
            (QMessageBox.information if ok else QMessageBox.warning)(self, "Offline AI", msg)
        self._pull_worker.done.connect(_done)
        self._pull_worker.start()

    def reject(self):
        w = getattr(self, "_pull_worker", None)
        if w is not None and w.isRunning():
            w.stop()
            w.wait(3000)
        super().reject()

    def _on_service_changed(self) -> None:
        _label, host, port = _EMAIL_SERVICES[self._service.currentIndex()]
        custom = not host
        if not custom:
            self._host.setText(host)
            self._port.setText(port)
        self._host.setEnabled(custom)
        self._port.setEnabled(custom)

    # -- voice preview --------------------------------------------------------
    def _on_preview_voice(self) -> None:
        engine = self._tts.currentData()
        voice = self._edge_voice.text().strip() or "en-US-JennyNeural"
        sample = "Hello, I'm EV. This is how I'll sound."

        def _speak() -> tuple[bool, str]:
            if engine == "edge":
                from voice.edge_tts_backend import EdgeTTS, EdgeTTSError
                try:
                    EdgeTTS(voice=voice, rate=settings.EDGE_TTS_RATE).speak(sample)
                    return True, ""
                except EdgeTTSError as e:
                    return False, f"The natural voice isn't available: {e}"
            from voice.text_to_speech import TextToSpeech
            TextToSpeech(voice_gender=settings.TTS_VOICE).speak(sample)
            return True, ""

        self._preview_btn.setEnabled(False)
        self._preview_btn.setText("Playing…")
        self._voice_worker = _TaskWorker(_speak, self)

        def _finished(ok: bool, message: str) -> None:
            self._preview_btn.setEnabled(True)
            self._preview_btn.setText("▶ Preview this voice (without saving)")
            if not ok:
                QMessageBox.warning(self, "Voice preview", message)

        self._voice_worker.done.connect(_finished)
        self._voice_worker.start()

    # -- checks ---------------------------------------------------------------
    def _run_check(self, button: QPushButton, title: str, fn) -> None:
        button.setEnabled(False)
        original = button.text()
        button.setText("Checking…")
        self._worker = _TaskWorker(fn, self)

        def _finished(ok: bool, message: str) -> None:
            button.setEnabled(True)
            button.setText(original)
            (QMessageBox.information if ok else QMessageBox.warning)(self, title, message)

        self._worker.done.connect(_finished)
        self._worker.start()

    def _on_check_key(self) -> None:
        provider = self._provider.currentData()
        if provider in KEYLESS_PROVIDERS:
            self._run_check(self._check_key_btn, "Check", lambda: _check_keyless(provider))
            return
        key = self._api_key.text().strip()
        if not key and provider == self._initial_provider:
            key = settings.AI_API_KEY
        if not key:
            QMessageBox.warning(self, "Check API key", "Enter an API key first.")
            return
        self._run_check(self._check_key_btn, "Check API key", lambda: _check_api_key(provider, key, self._base_url.text().strip()))

    def _on_test_email(self) -> None:
        address = self._email.text().strip()
        password = "".join((self._email_password.text() or settings.EMAIL_APP_PASSWORD).split())
        port = self._port.text().strip()
        if not address or not password or not port.isdigit():
            QMessageBox.warning(
                self, "Test email",
                "Fill in the email address, app password and a numeric port first.",
            )
            return
        host = self._host.text().strip()
        self._run_check(
            self._test_email_btn, "Test email",
            lambda: _send_test_email(host, int(port), address, password),
        )

    # -- google ---------------------------------------------------------------
    def _on_google_connect(self) -> None:
        from core import google_account
        if self._g_keys.isVisible():
            cid, secret = self._g_id.text().strip(), self._g_secret.text().strip() or google_account.client_keys()[1]
            google_account.save_client_keys(cid, secret)
        self._g_connect.setEnabled(False)
        self._g_connect.setText("Waiting for browser…")
        self._worker = _TaskWorker(google_account.connect, self)

        def _finished(ok: bool, message: str) -> None:
            self._g_connect.setEnabled(True)
            self._g_connect.setText("SIGN IN WITH GOOGLE")
            self._g_status.setText(google_account.status())
            if ok:
                import threading
                threading.Thread(target=lambda: google_account.auto_sync_contacts(force=True), daemon=True).start()
            (QMessageBox.information if ok else QMessageBox.warning)(self, "Google", message)

        self._worker.done.connect(_finished)
        self._worker.start()

    def _on_google_import(self) -> None:
        from tools import google_tools

        def work():
            r = google_tools.import_google_contacts()
            if "error" in r:
                return False, r["error"]
            return True, f"Added {r['added']} contact(s) to Saved contacts. {r['skipped']} skipped (already saved, or no usable number)."
        self._run_check(self._g_import, "Google contacts", work)

    def _on_google_disconnect(self) -> None:
        from core import google_account
        QMessageBox.information(self, "Google", google_account.disconnect())
        self._g_status.setText(google_account.status())

    # -- save -----------------------------------------------------------------
    def _on_save(self) -> None:
        provider = self._provider.currentData()
        provider_changed = provider != self._initial_provider
        new_key = self._api_key.text().strip()
        if provider_changed and not new_key and provider not in KEYLESS_PROVIDERS:
            QMessageBox.warning(
                self, "API key needed",
                "You changed the provider, so enter an API key for the new one "
                "(the saved key belongs to the old provider).",
            )
            return

        port = self._port.text().strip()
        if not port.isdigit():
            QMessageBox.warning(self, "Email port", "The email port should be a number, like 587 or 465.")
            return

        updates: dict[str, str | None] = {
            "AI_PROVIDER": provider,
            "AI_BASE_URL": (self._base_url.text().strip() or None) if provider == "custom" else None,
            "AI_MODEL": self._model.text().strip() or None,
            "EMAIL_ADDRESS": self._email.text().strip(),
            "EMAIL_SMTP_HOST": self._host.text().strip(),
            "EMAIL_SMTP_PORT": port,
            "WAKE_WORD": self._wake.text().strip() or "hey ev",
            "TTS_PROVIDER": self._tts.currentData(),
            "EDGE_TTS_VOICE": self._edge_voice.text().strip() or "en-US-JennyNeural",
        }
        if new_key:
            updates["AI_API_KEY"] = new_key
        fb_provider = self._fb_provider.currentData() or ""
        updates["AI_FALLBACK_PROVIDER"] = fb_provider or None
        updates["AI_FALLBACK_MODEL"] = (self._fb_model.text().strip() or None) if fb_provider else None
        if not fb_provider:
            updates["AI_FALLBACK_KEY"] = None
        elif self._fb_key.text().strip():
            updates["AI_FALLBACK_KEY"] = self._fb_key.text().strip()
        new_email_password = self._email_password.text().strip()
        if new_email_password:
            updates["EMAIL_APP_PASSWORD"] = "".join(new_email_password.split())
        if provider_changed:
            # A vision model set for the old provider won't exist on the new
            # one — drop it so the new provider's default is used.
            updates["AI_VISION_MODEL"] = None

        try:
            update_env(updates)
        except OSError as e:
            QMessageBox.warning(self, "Couldn't save", f"Writing the .env file failed: {e}")
            return

        answer = QMessageBox.question(
            self, "Saved",
            "Saved. These apply after a restart — restart EV.AI now?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes,
        )
        self.accept()
        if answer == QMessageBox.Yes:
            _restart_app()


def _restart_app() -> None:
    """Starts a fresh copy of EV.AI, then closes this one."""
    from core import updater as _updater
    if getattr(sys, "frozen", False) and _updater.PENDING_SCRIPT is not None:
        # A downloaded update is waiting: the helper swaps the files once we
        # close, then starts the new EV_AI.exe.
        command = ["cmd.exe", "/c", str(_updater.PENDING_SCRIPT)]
    elif getattr(sys, "frozen", False):
        command = [sys.executable]
    else:
        command = [sys.executable, str(APP_ROOT / "main.py")]
    flags = 0
    updating = bool(getattr(sys, "frozen", False) and _updater.PENDING_SCRIPT is not None)
    if os.name == "nt":
        # The update helper runs with no console window. (DETACHED_PROCESS and
        # CREATE_NO_WINDOW can't be combined: the console window would show.)
        flags = (0x08000000 | 0x00000200) if updating else (0x00000008 | 0x00000200)
    try:
        subprocess.Popen(command, cwd=str(APP_ROOT), creationflags=flags, close_fds=True,
                         env=dict(os.environ, EV_AI_RESTARTING="1"))       # the new copy waits for this one to close
    except OSError as e:
        QMessageBox.warning(None, "Restart", f"Couldn't restart automatically ({e}). Please start EV.AI again yourself.")
        return
    app = QApplication.instance()
    for widget in app.topLevelWidgets():
        if hasattr(widget, "allow_close"):
            widget.allow_close()
    app.closeAllWindows()
    QTimer.singleShot(0, app.quit)
    if updating:
        # Make sure the process really ends so the helper can replace the files.
        # A plain thread timer, not a Qt one: if shutdown handlers block the Qt event loop,
        # a Qt timer never fires and EV AI stays alive, which kept update files locked.
        import threading

        def _hard_exit():
            # os._exit still runs every loaded library's shutdown code (camera, audio, AI libraries),
            # and one of them can hang or crash while Windows waits, so the process stays listed and keeps
            # the update files locked. TerminateProcess ends it immediately instead.
            try:
                import ctypes
                ctypes.windll.kernel32.TerminateProcess(ctypes.windll.kernel32.GetCurrentProcess(), 0)
            except Exception:
                pass
            os._exit(0)
        _t = threading.Timer(1.5, _hard_exit)
        _t.daemon = True
        _t.start()
