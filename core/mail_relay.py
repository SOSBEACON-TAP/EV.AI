"""
core/mail_relay.py
--------------------
EV's shared mail service: send an email from EV's own mailbox without the user having to set up an email account and without any password
inside the app. It talks to a small Google Apps Script web app (see relay/README.md) that runs as the EV Gmail account.

It is OFF until the user agrees (Settings, Accounts, "Use EV's shared mail service"), because the message passes through EV's mailbox, which
keeps a copy in its Sent folder.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
import uuid

from config import APP_ROOT
from core import user_prefs

DEFAULT_URL = ""        # filled in once the relay is deployed (relay/README.md); users can also paste their own in Settings
_ID_FILE = APP_ROOT / "data" / "install_id.txt"
_EMAIL = re.compile(r"^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$")


def url() -> str:
    return (user_prefs.get("mail_relay_url") or DEFAULT_URL).strip()


def available() -> bool:
    return url().startswith("https://")


def enabled() -> bool:
    return bool(user_prefs.get("mail_relay_ok")) and available()


def install_id() -> str:
    """A random id for this installation (not tied to a name or account); the relay uses it only to count messages per day."""
    try:
        t = _ID_FILE.read_text(encoding="utf-8").strip()
        if re.fullmatch(r"[0-9a-f]{32}", t):
            return t
    except OSError:
        pass
    t = uuid.uuid4().hex
    try:
        _ID_FILE.parent.mkdir(parents=True, exist_ok=True)
        _ID_FILE.write_text(t, encoding="utf-8")
    except OSError:
        pass
    return t


def send(to: str, subject: str, body: str, reply_to: str = "", opener=urllib.request.urlopen) -> dict:
    payload = {"install": install_id(), "to": to, "subject": subject, "body": body}
    if _EMAIL.match(reply_to or ""):
        payload["reply_to"] = reply_to
    req = urllib.request.Request(url(), data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with opener(req, timeout=30) as r:            # Apps Script answers a POST with a redirect to the result; urllib follows it
            data = json.loads(r.read().decode("utf-8", "ignore") or "{}")
    except urllib.error.URLError as e:
        return {"error": f"Couldn't reach EV's mail service: {e}"}
    except ValueError:
        return {"error": "EV's mail service gave an answer I couldn't read."}
    if data.get("ok"):
        return {"status": "sent", "via": "EV's shared mail service"}
    return {"error": "EV's mail service said: " + str(data.get("error", "not sent"))}
