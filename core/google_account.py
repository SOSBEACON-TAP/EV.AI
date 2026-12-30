"""
core/google_account.py
------------------------
Link your Google account so EV can read your Google Calendar, add events, and bring in your Google Contacts.

How it signs in: the standard "installed app" flow. EV opens Google's own sign-in page in your browser, you approve, and Google
sends a one-time code back to a tiny listener on THIS computer (127.0.0.1). Your Google password never touches EV. EV keeps only
a refresh token in data/google_token.json, and you can disconnect (which also tells Google to revoke it) at any time.

One-time setup (EV cannot ship its own key, Google asks every app for one): in https://console.cloud.google.com create a project,
turn on "Google Calendar API" and "People API", create an OAuth client of type "Desktop app", add yourself as a test user, and
paste the Client ID and Client secret into Settings -> AI, email & voice -> GOOGLE.

What EV asks for: calendar events (read and add) and contacts (read only). It never sends email or reads Drive.
"""
from __future__ import annotations

import base64
import hashlib
import http.server
import json
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime, timedelta, timezone
from pathlib import Path

from config import APP_ROOT
from core.env_file import read_value, update_env

_TOKEN = APP_ROOT / "data" / "google_token.json"
SCOPES = ["openid", "email",
          "https://www.googleapis.com/auth/calendar.events",
          "https://www.googleapis.com/auth/contacts.readonly",
          "https://www.googleapis.com/auth/gmail.send"]       # send only: EV cannot read your mail
_GMAIL_SEND = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"
_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
_TOKEN_URL = "https://oauth2.googleapis.com/token"
_REVOKE = "https://oauth2.googleapis.com/revoke"
_CAL = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
_PEOPLE = "https://people.googleapis.com/v1/people/me/connections"


class GoogleError(Exception):
    pass


# ------------------------------------------------------------------ keys + token file
def _bundled_client() -> tuple[str, str]:
    """The sign-in key that ships inside EV AI (written by the build from repository secrets), or ('', '')."""
    from pathlib import Path
    try:
        d = json.loads((Path(__file__).resolve().parent.parent / "google_client.json").read_text(encoding="utf-8-sig"))
        return str(d.get("client_id", "")).strip(), str(d.get("client_secret", "")).strip()
    except (OSError, ValueError, AttributeError):
        return "", ""


def has_builtin_client() -> bool:
    return all(_bundled_client())


def client_keys() -> tuple[str, str]:
    """A key typed into Settings (or .env) wins; otherwise the one built into EV AI."""
    own = read_value("GOOGLE_CLIENT_ID").strip(), read_value("GOOGLE_CLIENT_SECRET").strip()
    return own if all(own) else _bundled_client()


def save_client_keys(client_id: str, client_secret: str) -> None:
    update_env({"GOOGLE_CLIENT_ID": client_id.strip() or None, "GOOGLE_CLIENT_SECRET": client_secret.strip() or None})


def _path() -> Path:
    """This person's token file (everyone but the first account on the PC has a private data folder)."""
    from core import userctx
    return userctx.resolve(_TOKEN)


def _load() -> dict:
    try:
        d = json.loads(_path().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _store(d: dict) -> None:
    _path().parent.mkdir(parents=True, exist_ok=True)
    _path().write_text(json.dumps(d), encoding="utf-8")


def connected() -> bool:
    return bool(_load().get("refresh_token"))


def account_email() -> str:
    return _load().get("email", "")


def has_scope(name: str) -> bool:
    """True when the signed-in account allowed `name` (a scope's last part, such as gmail.send)."""
    return any(x.endswith("/" + name) for x in _load().get("scope", "").split())


def send_mail(to: str, subject: str, body: str, html: str = "", from_name: str = "EV AI") -> dict:
    """Sends an email from the linked Google account (Gmail API, send-only permission).
    Gmail always sends from the account you signed in with; only the display name ("EV AI") can differ."""
    from email.message import EmailMessage
    from email.utils import formataddr, formatdate, make_msgid
    if not has_scope("gmail.send"):
        raise GoogleError("This Google sign-in doesn't allow sending email yet. Press DISCONNECT, then sign in again and allow sending.")
    m = EmailMessage()
    m["To"], m["Subject"] = to, subject
    me = account_email()
    if me:
        m["From"] = formataddr((from_name, me)) if from_name else me
        m["Reply-To"] = me
    m["Date"] = formatdate(localtime=True)
    m["Message-ID"] = make_msgid(domain=(me.split("@")[-1] if "@" in me else "gmail.com"))
    m.set_content(body)
    if html:
        m.add_alternative(html, subtype="html")
    r = _api("POST", _GMAIL_SEND, body={"raw": base64.urlsafe_b64encode(m.as_bytes()).decode()})
    return {"status": "sent", "id": r.get("id", ""), "from": me}


def status() -> str:
    if connected():
        return "Connected" + (f" as {account_email()}" if account_email() else "") + "."
    cid, _ = client_keys()
    return "Not connected." if cid else "Not connected. This copy of EV AI has no Google key built in: paste your own below."


# ------------------------------------------------------------------ http
def _post_form(url: str, data: dict, timeout: float = 20) -> dict:
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode(), method="POST",
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode()).get("error_description") or str(e.code)
        except Exception:
            msg = str(e.code)
        raise GoogleError(f"Google said: {msg}")
    except OSError as e:
        raise GoogleError(f"Couldn't reach Google: {e}")


def _jwt_email(id_token: str) -> str:
    try:
        part = id_token.split(".")[1]
        part += "=" * (-len(part) % 4)
        return json.loads(base64.urlsafe_b64decode(part)).get("email", "")
    except Exception:
        return ""


def _access_token() -> str:
    d = _load()
    if not d.get("refresh_token"):
        raise GoogleError("Google is not linked yet. Open Settings -> AI, email & voice -> GOOGLE and press CONNECT.")
    if d.get("access_token") and d.get("expires_at", 0) > time.time() + 60:
        return d["access_token"]
    cid, secret = client_keys()
    r = _post_form(_TOKEN_URL, {"client_id": cid, "client_secret": secret, "refresh_token": d["refresh_token"],
                                "grant_type": "refresh_token"})
    d["access_token"] = r["access_token"]
    d["expires_at"] = time.time() + int(r.get("expires_in", 3000))
    _store(d)
    return d["access_token"]


def _api(method: str, url: str, params: dict | None = None, body: dict | None = None) -> dict:
    if params:
        url += "?" + urllib.parse.urlencode(params)
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": "Bearer " + _access_token(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise GoogleError("Google refused. Is the Calendar / People API turned on, and did you approve access? "
                              "Try DISCONNECT and CONNECT again.")
        raise GoogleError(f"Google returned an error ({e.code}).")
    except OSError as e:
        raise GoogleError(f"Couldn't reach Google: {e}")


# ------------------------------------------------------------------ sign-in
def _authorize(scopes: list[str], cid: str, timeout: float, open_browser, *, offline: bool, page: str,
               retry_hint: str, nonce: str = "") -> tuple[str, str, str, str]:
    """Opens Google's account chooser and waits for the answer on a one-use address on this PC.
    Returns (error, code, redirect, verifier): `error` is a sentence, or "" when `code` is ready to be exchanged."""
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    got: dict = {}
    done = threading.Event()
    body = ("<html><body style='font-family:sans-serif;background:#0a0f14;color:#e6f6ff;text-align:center;padding-top:80px'>"
            f"<h2>{page}</h2><p>You can close this tab.</p></body></html>").encode()

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if "code" in q or "error" in q:
                got["code"] = (q.get("code") or [""])[0]
                got["error"] = (q.get("error") or [""])[0]
                got["state"] = (q.get("state") or [""])[0]
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(body)
                done.set()
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    redirect = f"http://127.0.0.1:{srv.server_port}"
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        params = {"client_id": cid, "redirect_uri": redirect, "response_type": "code", "scope": " ".join(scopes),
                  "code_challenge": challenge, "code_challenge_method": "S256", "state": state}
        if offline:
            params.update({"access_type": "offline", "prompt": "select_account consent"})   # "Choose an account" screen
        else:
            params["prompt"] = "select_account"
        if nonce:
            params["nonce"] = nonce
        open_browser(_AUTH + "?" + urllib.parse.urlencode(params))
        if not done.wait(timeout):
            return f"Timed out waiting for you to approve in the browser. {retry_hint}", "", redirect, verifier
    finally:
        srv.shutdown()
        srv.server_close()
    if got.get("error") or not got.get("code"):
        return f"Google sign-in was cancelled ({got.get('error') or 'no code'}).", "", redirect, verifier
    if got.get("state") != state:
        return "Sign-in answer did not match (possible interference). Nothing was saved.", "", redirect, verifier
    return "", got["code"], redirect, verifier


def connect(timeout: float = 180.0, open_browser=webbrowser.open) -> tuple[bool, str]:
    """Runs the sign-in. Blocks until you approve in the browser (or the time runs out). Call it off the GUI thread."""
    cid, secret = client_keys()
    if not cid or not secret:
        return False, "Paste your Google Client ID and Client secret first (see the steps under the buttons)."
    err, code, redirect, verifier = _authorize(SCOPES, cid, timeout, open_browser, offline=True,
                                               page="EV AI is linked to your Google account.",
                                               retry_hint="Press CONNECT to try again.")
    if err:
        return False, err
    try:
        r = _post_form(_TOKEN_URL, {"client_id": cid, "client_secret": secret, "code": code, "redirect_uri": redirect,
                                    "grant_type": "authorization_code", "code_verifier": verifier})
    except GoogleError as e:
        return False, str(e)
    if not r.get("refresh_token"):
        return False, "Google did not give a long-lived key. Remove EV AI at myaccount.google.com/permissions and try again."
    _store({"refresh_token": r["refresh_token"], "access_token": r.get("access_token", ""), "scope": r.get("scope", ""),
            "expires_at": time.time() + int(r.get("expires_in", 3000)), "email": _jwt_email(r.get("id_token", ""))})
    return True, status()


def _jwt_claims(id_token: str) -> dict:
    try:
        part = id_token.split(".")[1]
        part += "=" * (-len(part) % 4)
        d = json.loads(base64.urlsafe_b64decode(part))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def can_sign_in() -> bool:
    cid, secret = client_keys()
    return bool(cid and secret)


def sign_in_identity(timeout: float = 180.0, open_browser=webbrowser.open) -> tuple[bool, str, dict]:
    """"Continue with Google": proves which Gmail this person owns. Asks only for the name, address and picture, keeps
    no token afterwards, and returns {"sub", "email", "email_verified", "name", "picture"}. Off the GUI thread."""
    cid, secret = client_keys()
    if not cid or not secret:
        return False, "Google sign-in isn't set up in this copy of EV AI yet. Use your Gmail and a password instead.", {}
    nonce = secrets.token_urlsafe(16)
    err, code, redirect, verifier = _authorize(["openid", "email", "profile"], cid, timeout, open_browser, offline=False,
                                               page="You're signed in to EV AI with Google.", retry_hint="Try again.",
                                               nonce=nonce)
    if err:
        return False, err, {}
    try:
        r = _post_form(_TOKEN_URL, {"client_id": cid, "client_secret": secret, "code": code, "redirect_uri": redirect,
                                    "grant_type": "authorization_code", "code_verifier": verifier})
    except GoogleError as e:
        return False, str(e), {}
    claims = _jwt_claims(r.get("id_token", ""))        # came straight from Google's token address over TLS
    iss_ok = claims.get("iss") in ("https://accounts.google.com", "accounts.google.com")
    aud_ok = claims.get("aud") == cid
    try:
        fresh = float(claims.get("exp", 0)) > time.time() - 60
    except (TypeError, ValueError):
        fresh = False
    if not (iss_ok and aud_ok and fresh and claims.get("nonce") == nonce and claims.get("sub") and claims.get("email")):
        return False, "Google's answer couldn't be checked, so nothing was done. Try again.", {}
    verified = str(claims.get("email_verified")).lower() == "true"
    return True, "ok", {"sub": str(claims["sub"]), "email": str(claims["email"]).lower(), "email_verified": verified,
                        "name": str(claims.get("name") or ""), "picture": str(claims.get("picture") or "")}


def disconnect() -> str:
    d = _load()
    tok = d.get("refresh_token")
    if tok:
        try:
            _post_form(_REVOKE, {"token": tok}, timeout=10)
        except GoogleError:
            pass
    try:
        _path().unlink()
    except OSError:
        pass
    return "Google account disconnected."


# ------------------------------------------------------------------ calendar
def _when(item: dict) -> tuple[str, bool]:
    s = item.get("start", {})
    return (s.get("dateTime") or s.get("date") or ""), "dateTime" not in s


def upcoming_events(days: int = 7, limit: int = 10) -> list[dict]:
    now = datetime.now(timezone.utc)
    r = _api("GET", _CAL, {"timeMin": now.isoformat().replace("+00:00", "Z"),
                           "timeMax": (now + timedelta(days=max(1, min(int(days), 60)))).isoformat().replace("+00:00", "Z"),
                           "singleEvents": "true", "orderBy": "startTime", "maxResults": max(1, min(int(limit), 25))})
    out = []
    for it in r.get("items", []):
        start, all_day = _when(it)
        out.append({"title": it.get("summary", "(no title)"), "start": start, "all_day": all_day,
                    "where": it.get("location", "")})
    return out


def add_event(title: str, start: str, minutes: int = 60, where: str = "") -> dict:
    """`start` is a local date and time such as 2026-12-03T15:00 (read in this computer's time zone)."""
    try:
        begin = datetime.fromisoformat(start.strip()).astimezone()
    except ValueError:
        raise GoogleError("I couldn't read that date. Use a form like 2026-12-03T15:00.")
    end = begin + timedelta(minutes=max(5, min(int(minutes), 1440)))
    body = {"summary": title.strip() or "Event", "start": {"dateTime": begin.isoformat()}, "end": {"dateTime": end.isoformat()}}
    if where:
        body["location"] = where
    r = _api("POST", _CAL, body=body)
    return {"title": r.get("summary", title), "start": begin.isoformat(), "link": r.get("htmlLink", "")}


# ------------------------------------------------------------------ contacts
def fetch_contacts(limit: int = 2000) -> list[dict]:
    out, token = [], ""
    while len(out) < limit:
        p = {"personFields": "names,phoneNumbers,emailAddresses", "pageSize": 500}
        if token:
            p["pageToken"] = token
        r = _api("GET", _PEOPLE, p)
        for person in r.get("connections", []):
            names, phones, mails = person.get("names", []), person.get("phoneNumbers", []), person.get("emailAddresses", [])
            if not names or not (phones or mails):
                continue
            out.append({"name": names[0].get("displayName", "").strip(),
                        "phone": (phones[0].get("canonicalForm") or phones[0].get("value", "")) if phones else "",
                        "email": mails[0].get("value", "") if mails else ""})
        token = r.get("nextPageToken", "")
        if not token:
            break
    return out


def import_contacts() -> dict:
    """Adds your Google contacts to EV's Saved contacts. Names EV already has are left alone."""
    from tools import contacts
    have = {c["name"].lower() for c in contacts.all_contacts()}
    added = skipped = 0
    for c in fetch_contacts():
        if not c["name"] or c["name"].lower() in have:
            skipped += 1
            continue
        r = contacts.set_contact(c["name"], c["email"], c["phone"])
        if "error" in r:      # a number that does not look right: keep the email part if there is one
            r = contacts.set_contact(c["name"], c["email"], "") if c["email"] else r
        if "error" in r:
            skipped += 1
        else:
            added += 1
            have.add(c["name"].lower())
    return {"added": added, "skipped": skipped}


def auto_sync_contacts(min_hours: float = 6.0, force: bool = False) -> dict | None:
    """Copies new Google contacts into EV in the background. Does nothing unless Google is connected with the
    contacts permission, and at most once every `min_hours`. Returns the counts, or None when it did not run."""
    if not connected() or not has_scope("contacts.readonly"):
        return None
    from core import user_prefs
    try:
        last = float(user_prefs.get("contacts_last_sync") or 0)
    except (TypeError, ValueError):
        last = 0.0
    if not force and time.time() - last < min_hours * 3600:
        return None
    try:
        r = import_contacts()
    except Exception as e:                                          # noqa: BLE001
        print(f"[EV AI] contact sync: {e}")
        return None
    user_prefs.set_value("contacts_last_sync", time.time())
    return r
