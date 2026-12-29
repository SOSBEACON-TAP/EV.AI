"""
core/accounts.py
----------------
EV AI's own account database (data/accounts.db, SQLite): who has an account on this PC, how they sign in, and
their profile. Nothing here talks to the internet; core/account_flow.py adds the Supabase and Google parts.

What it guarantees:
  * passwords are stored only as salted scrypt hashes (core/passwords.py) and never written to a log
  * the same Gmail can't be registered twice, even written with dots, +tags or as googlemail.com
  * sign-in errors are always the same sentence, and wrong guesses slow the account down (30 s, 60 s, ... 15 min)
  * session tokens are random; only their SHA-256 is stored, and each has an expiry
  * recovery codes are shown once and stored hashed; using one switches every session off
  * deleting an account removes its rows (the files are removed by account_flow with core/userctx.wipe)

Standard library only.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from core import passwords, profile_options, userctx

REQUIRE_GMAIL = True                 # EV accounts are Gmail addresses; set False to accept any address
GMAIL_DOMAINS = ("gmail.com", "googlemail.com")
MAX_FAILS = 5                        # wrong passwords in a row before the account slows down
SESSION_ONLY_HOURS = 12              # a sign-in that isn't remembered lasts this long
STAY_CHOICES = ("0", "1", "7", "30")  # days to stay signed in; "0" = ask every time
CLOUD_STATES = ("off", "pending", "linked", "relink")
GENERIC_LOGIN = "That Gmail and password don't match. Check them and try again."
SCHEMA_VERSION = 1

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    pw_hash TEXT,
    google_sub TEXT,
    avatar INTEGER NOT NULL DEFAULT 0,
    profile TEXT NOT NULL DEFAULT '{}',
    consent TEXT NOT NULL DEFAULT '{}',
    created REAL NOT NULL,
    last_login REAL NOT NULL DEFAULT 0,
    failed INTEGER NOT NULL DEFAULT 0,
    locked_until REAL NOT NULL DEFAULT 0,
    onboarded INTEGER NOT NULL DEFAULT 0,
    cloud_state TEXT NOT NULL DEFAULT 'off',
    stay_signed_in TEXT NOT NULL DEFAULT '7'
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created REAL NOT NULL,
    expires REAL NOT NULL,
    kind TEXT NOT NULL DEFAULT 'remember'
);
CREATE TABLE IF NOT EXISTS recovery_codes (
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    prefix TEXT NOT NULL,
    code_hash TEXT NOT NULL,
    used REAL NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, prefix)
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT,
    ts REAL NOT NULL,
    kind TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class AccountError(Exception):
    """Something the person can fix. `code` is for the UI, `message` is the plain sentence to show."""

    def __init__(self, code: str, message: str, retry_after: int = 0):
        super().__init__(message)
        self.code, self.message, self.retry_after = code, message, int(retry_after)


class AccountsUnavailable(Exception):
    """The account file can't be opened (damaged or locked)."""


@dataclass
class Account:
    id: str
    email: str
    full_name: str
    created: float
    last_login: float
    is_owner: bool
    onboarded: bool
    has_password: bool
    google_linked: bool
    cloud_state: str
    stay_signed_in: str
    avatar: bool
    profile: dict = field(default_factory=dict)
    consent: dict = field(default_factory=dict)

    @property
    def first_name(self) -> str:
        return (self.profile.get("nickname") or self.full_name.split()[0]).strip()

    @property
    def data_dir(self) -> Path:
        base = userctx.data_dir()
        return base if self.is_owner else base / "users" / self.id

    @property
    def avatar_file(self) -> Path:
        return self.data_dir / "profile_avatar.png"


# ------------------------------------------------------------------ input rules (pure functions)
_EMAIL = re.compile(r"[a-z0-9.+_%\-]{1,64}@[a-z0-9\-]+(\.[a-z0-9\-]+)+")
_GMAIL_LOCAL = re.compile(r"[a-z0-9.+]+")


def clean_email(email: str) -> str:
    addr = (email or "").strip().lower()
    if not addr or len(addr) > 254 or not _EMAIL.fullmatch(addr):
        raise AccountError("email", "Enter a valid Gmail address, like name@gmail.com.")
    local, domain = addr.rsplit("@", 1)
    if REQUIRE_GMAIL:
        if domain not in GMAIL_DOMAINS:
            raise AccountError("email", "EV accounts use a Gmail address (name@gmail.com).")
        if not _GMAIL_LOCAL.fullmatch(local) or len(local.split("+")[0].replace(".", "")) < 3:
            raise AccountError("email", "That doesn't look like a Gmail address. Check it for typos.")
    return addr


def email_key(addr: str) -> str:
    """One key per real mailbox: Gmail ignores dots and +tags, and googlemail.com is gmail.com."""
    local, domain = addr.strip().lower().rsplit("@", 1)
    if domain in GMAIL_DOMAINS:
        return local.split("+")[0].replace(".", "") + "@gmail.com"
    return local + "@" + domain


def clean_name(name: str) -> str:
    n = " ".join((name or "").split())
    if len(n) < 2:
        raise AccountError("name", "Enter your full name.")
    if len(n) > profile_options.NAME_MAX:
        raise AccountError("name", f"Use at most {profile_options.NAME_MAX} characters for your name.")
    if not any(c.isalpha() for c in n) or not all(c.isalpha() or c in " .'’-" for c in n):
        raise AccountError("name", "Use letters only in your name.")
    return n


def _wait_text(seconds: int) -> str:
    seconds = max(1, int(seconds))
    if seconds < 90:
        return f"{seconds} seconds"
    return f"{(seconds + 59) // 60} minutes"


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# ------------------------------------------------------------------ the database
class Accounts:
    def __init__(self, path=None, now=time.time):
        self._path = Path(path) if path else userctx.data_dir() / "accounts.db"
        self._now = now
        self._lock = threading.RLock()
        self._unknown: dict[str, tuple[int, float]] = {}      # throttle for emails that have no account
        self._init()

    # -- plumbing
    def _init(self) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._db() as con:
                con.executescript(_SCHEMA)
                con.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            try:
                os.chmod(self._path, 0o600)
            except OSError:
                pass
        except (sqlite3.DatabaseError, OSError) as e:
            raise AccountsUnavailable(str(e)) from e

    @contextmanager
    def _db(self):
        with self._lock:
            con = sqlite3.connect(str(self._path), timeout=10)
            con.row_factory = sqlite3.Row
            con.execute("PRAGMA foreign_keys = ON")
            try:
                yield con
                con.commit()
            except BaseException:
                con.rollback()
                raise
            finally:
                con.close()

    def _acct(self, row) -> Account:
        try:
            profile = json.loads(row["profile"] or "{}")
        except ValueError:
            profile = {}
        try:
            consent = json.loads(row["consent"] or "{}")
        except ValueError:
            consent = {}
        owner = self.get_meta("owner_id") == row["id"]
        return Account(
            id=row["id"], email=row["email"], full_name=row["full_name"], created=row["created"],
            last_login=row["last_login"], is_owner=owner, onboarded=bool(row["onboarded"]),
            has_password=bool(row["pw_hash"]), google_linked=bool(row["google_sub"]), cloud_state=row["cloud_state"],
            stay_signed_in=row["stay_signed_in"], avatar=bool(row["avatar"]),
            profile=profile if isinstance(profile, dict) else {}, consent=consent if isinstance(consent, dict) else {})

    def _event(self, con, uid, kind: str, detail: str = "") -> None:
        con.execute("INSERT INTO events(user_id, ts, kind, detail) VALUES (?,?,?,?)", (uid, self._now(), kind, detail[:200]))
        con.execute("DELETE FROM events WHERE user_id IS ? AND id NOT IN "
                    "(SELECT id FROM events WHERE user_id IS ? ORDER BY id DESC LIMIT 200)", (uid, uid))

    def get_meta(self, key: str, default: str = "") -> str:
        with self._db() as con:
            row = con.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    def set_meta(self, key: str, value: str) -> None:
        with self._db() as con:
            if value:
                con.execute("INSERT INTO meta(key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                            (key, value))
            else:
                con.execute("DELETE FROM meta WHERE key=?", (key,))

    # -- lookups
    def count(self) -> int:
        with self._db() as con:
            return con.execute("SELECT COUNT(*) FROM users").fetchone()[0]

    def has_users(self) -> bool:
        return self.count() > 0

    def get(self, uid: str) -> Account | None:
        with self._db() as con:
            row = con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        return self._acct(row) if row else None

    def find(self, email: str) -> Account | None:
        try:
            key = email_key(clean_email(email))
        except AccountError:
            return None
        with self._db() as con:
            row = con.execute("SELECT * FROM users WHERE email_key=?", (key,)).fetchone()
        return self._acct(row) if row else None

    def last_email(self) -> str:
        return self.get_meta("last_email")

    # -- registering
    def register(self, *, email: str, full_name: str, password: str | None = None, google_sub: str = "",
                 email_verified: bool = False, profile: dict | None = None, consent: dict | None = None,
                 stay_signed_in: str = "7") -> Account:
        name = clean_name(full_name)
        addr = clean_email(email)
        key = email_key(addr)
        if google_sub and not email_verified:
            raise AccountError("unverified", "Google didn't confirm this Gmail address. Try again, or sign up with a password.")
        pw_hash = None
        if password or not google_sub:
            err = passwords.check_policy(password or "", addr, name)
            if err:
                raise AccountError("password", err)
            pw_hash = passwords.hash_password(password)
        if stay_signed_in not in STAY_CHOICES:
            stay_signed_in = "7"
        uid = uuid.uuid4().hex
        now = self._now()
        prof_d = profile_options.clean_profile(profile or {})
        if not (consent or {}).get("body_data"):                      # height and weight need the person's yes
            for k in profile_options.BODY_KEYS:
                prof_d.pop(k, None)
        prof = json.dumps(prof_d)
        try:
            with self._db() as con:
                if con.execute("SELECT 1 FROM users WHERE email_key=?", (key,)).fetchone():
                    raise AccountError("exists", "An EV account for this Gmail already exists on this PC. Sign in instead.")
                owner_id = self.get_meta("owner_id")
                owner_alive = bool(owner_id) and con.execute("SELECT 1 FROM users WHERE id=?", (owner_id,)).fetchone()
                con.execute(
                    "INSERT INTO users(id, email, email_key, full_name, pw_hash, google_sub, profile, consent, created, "
                    "last_login, stay_signed_in) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (uid, addr, key, name, pw_hash, google_sub or None, prof, json.dumps(consent or {}), now, now,
                     stay_signed_in))
                if not owner_alive:
                    con.execute("INSERT INTO meta(key, value) VALUES ('owner_id', ?) "
                                "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (uid,))
                self._event(con, uid, "register", "google" if google_sub else "password")
        except sqlite3.IntegrityError as e:
            raise AccountError("exists", "An EV account for this Gmail already exists on this PC. Sign in instead.") from e
        self.set_meta("last_email", addr)
        return self.get(uid)

    # -- signing in
    def _check_unknown(self, key: str) -> None:
        fails, until = self._unknown.get(key, (0, 0.0))
        now = self._now()
        if until > now:
            wait = int(until - now) + 1
            raise AccountError("locked", f"Too many tries. Wait {_wait_text(wait)} and try again.", wait)

    def _unknown_fail(self, key: str) -> None:
        fails, _until = self._unknown.get(key, (0, 0.0))
        fails += 1
        until = self._now() + min(900, 30 * 2 ** (fails - MAX_FAILS)) if fails >= MAX_FAILS else 0.0
        if len(self._unknown) > 500:
            self._unknown.clear()
        self._unknown[key] = (fails, until)

    def _locked(self, row) -> None:
        now = self._now()
        if row["locked_until"] > now:
            wait = int(row["locked_until"] - now) + 1
            raise AccountError("locked", f"Too many wrong tries. Wait {_wait_text(wait)} and try again.", wait)

    def _fail(self, uid: str) -> None:
        """Counts one wrong guess; from the fifth in a row the account waits 30 s, then 60 s, up to 15 minutes."""
        now = self._now()
        with self._db() as con:
            con.execute("UPDATE users SET failed = failed + 1 WHERE id=?", (uid,))
            failed = con.execute("SELECT failed FROM users WHERE id=?", (uid,)).fetchone()["failed"]
            if failed >= MAX_FAILS:
                con.execute("UPDATE users SET locked_until=? WHERE id=?",
                            (now + min(900, 30 * 2 ** (failed - MAX_FAILS)), uid))
                if failed == MAX_FAILS:
                    self._event(con, uid, "locked", "too many wrong guesses")
            self._event(con, uid, "login_failed")

    def _ok(self, uid: str, kind: str, detail: str = "") -> None:
        with self._db() as con:
            con.execute("UPDATE users SET failed=0, locked_until=0, last_login=? WHERE id=?", (self._now(), uid))
            self._event(con, uid, kind, detail)

    def login(self, email: str, password: str) -> Account:
        try:
            key = email_key(clean_email(email))
        except AccountError:
            key = ""
        pw = password or ""
        if len(pw) > 1024:
            pw = pw[:1024]
        row = None
        if key:
            with self._db() as con:
                row = con.execute("SELECT * FROM users WHERE email_key=?", (key,)).fetchone()
        if row is None:
            self._check_unknown(key or "?")
            passwords.dummy_verify(pw)
            self._unknown_fail(key or "?")
            raise AccountError("bad_login", GENERIC_LOGIN)
        self._locked(row)
        if not row["pw_hash"]:
            raise AccountError("google_only", "This account signs in with Google. Use Continue with Google, "
                                              "or choose Forgot password to add a password.")
        if not passwords.verify_password(pw, row["pw_hash"]):
            self._fail(row["id"])
            raise AccountError("bad_login", GENERIC_LOGIN)
        if passwords.needs_rehash(row["pw_hash"]):
            with self._db() as con:
                con.execute("UPDATE users SET pw_hash=? WHERE id=?", (passwords.hash_password(pw), row["id"]))
        self._ok(row["id"], "login")
        self.set_meta("last_email", row["email"])
        return self.get(row["id"])

    def _match_identity(self, identity: dict):
        sub = str(identity.get("sub") or "")
        email = str(identity.get("email") or "")
        if not (sub and email and identity.get("email_verified")):
            raise AccountError("unverified", "Google didn't confirm this Gmail address. Try again.")
        try:
            key = email_key(clean_email(email))
        except AccountError as e:
            raise AccountError("email", e.message) from e
        with self._db() as con:
            row = con.execute("SELECT * FROM users WHERE google_sub=?", (sub,)).fetchone()
            if row is None:
                row = con.execute("SELECT * FROM users WHERE email_key=?", (key,)).fetchone()
        if row is not None and row["google_sub"] and row["google_sub"] != sub:
            raise AccountError("google_mismatch", "This Gmail is linked to a different Google account.")
        return row, sub

    def login_google(self, identity: dict) -> Account | None:
        """The account for a Google-verified Gmail, or None when this PC has no account for it yet."""
        row, sub = self._match_identity(identity)
        if row is None:
            return None
        if not row["google_sub"]:
            with self._db() as con:
                con.execute("UPDATE users SET google_sub=? WHERE id=?", (sub, row["id"]))
                self._event(con, row["id"], "google_linked")
        self._ok(row["id"], "login_google")
        self.set_meta("last_email", row["email"])
        return self.get(row["id"])

    # -- passwords
    def _set_password(self, con, uid: str, row, new_password: str) -> None:
        err = passwords.check_policy(new_password, row["email"], row["full_name"])
        if err:
            raise AccountError("password", err)
        con.execute("UPDATE users SET pw_hash=?, failed=0, locked_until=0 WHERE id=?",
                    (passwords.hash_password(new_password), uid))

    def set_password(self, uid: str, new_password: str, keep_token: str = "") -> Account:
        """Sets (or adds) the password and signs the account out everywhere else."""
        with self._db() as con:
            row = con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
            if row is None:
                raise AccountError("missing", "That account no longer exists.")
            self._set_password(con, uid, row, new_password)
            self._event(con, uid, "password_changed")
        self.end_all_sessions(uid, except_token=keep_token)
        return self.get(uid)

    def change_password(self, uid: str, old_password: str, new_password: str, keep_token: str = "") -> Account:
        with self._db() as con:
            row = con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if row is None:
            raise AccountError("missing", "That account no longer exists.")
        self._locked(row)
        if row["pw_hash"] and not passwords.verify_password(old_password or "", row["pw_hash"]):
            self._fail(uid)
            raise AccountError("bad_login", "Your current password isn't right.")
        return self.set_password(uid, new_password, keep_token)

    def verify_password(self, uid: str, password: str) -> bool:
        """Used before sensitive actions (deleting the account). Counts wrong guesses like a sign-in."""
        with self._db() as con:
            row = con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if row is None or not row["pw_hash"]:
            return False
        self._locked(row)
        if passwords.verify_password(password or "", row["pw_hash"]):
            return True
        self._fail(uid)
        return False

    def reset_with_identity(self, identity: dict, new_password: str) -> Account:
        """Forgot password: Google has proven this person owns the Gmail, so they may set a new password."""
        row, sub = self._match_identity(identity)
        if row is None:
            raise AccountError("missing", "There is no EV account for that Gmail on this PC.")
        with self._db() as con:
            self._set_password(con, row["id"], row, new_password)
            if not row["google_sub"]:
                con.execute("UPDATE users SET google_sub=? WHERE id=?", (sub, row["id"]))
            self._event(con, row["id"], "password_reset", "google")
        self.end_all_sessions(row["id"])
        return self.get(row["id"])

    def reset_verified_email(self, email: str, new_password: str) -> Account:
        """Forgot password, with ownership of the Gmail already proven (by an emailed code): set a new password."""
        acct = self.find(email)
        if acct is None:
            raise AccountError("missing", "There is no EV account for that Gmail on this PC.")
        with self._db() as con:
            row = con.execute("SELECT * FROM users WHERE id=?", (acct.id,)).fetchone()
            self._set_password(con, acct.id, row, new_password)
            self._event(con, acct.id, "password_reset", "emailed code")
        self.end_all_sessions(acct.id)
        return self.get(acct.id)

    # -- recovery codes
    def new_recovery_codes(self, uid: str, count: int = 8) -> list[str]:
        """Makes a fresh set (the old set stops working). The plain codes are returned once and never stored."""
        codes, rows = [], []
        for _ in range(max(1, count)):
            while True:
                code = passwords.new_recovery_code()
                if passwords.code_prefix(code) not in {passwords.code_prefix(c) for c in codes}:
                    break
            codes.append(code)
            rows.append((uid, passwords.code_prefix(code), passwords.hash_code(code)))
        with self._db() as con:
            con.execute("DELETE FROM recovery_codes WHERE user_id=?", (uid,))
            con.executemany("INSERT INTO recovery_codes(user_id, prefix, code_hash) VALUES (?,?,?)", rows)
            self._event(con, uid, "recovery_codes", "new set")
        return codes

    def recovery_codes_left(self, uid: str) -> int:
        with self._db() as con:
            return con.execute("SELECT COUNT(*) FROM recovery_codes WHERE user_id=? AND used=0", (uid,)).fetchone()[0]

    def use_recovery_code(self, email: str, code: str, new_password: str) -> Account:
        bad = AccountError("bad_code", "That recovery code didn't work. Check it and try again.")
        try:
            key = email_key(clean_email(email))
        except AccountError:
            key = ""
        row = None
        if key:
            with self._db() as con:
                row = con.execute("SELECT * FROM users WHERE email_key=?", (key,)).fetchone()
        if row is None:
            self._check_unknown(key or "?")
            passwords.dummy_verify(code or "")
            self._unknown_fail(key or "?")
            raise bad
        self._locked(row)
        prefix = passwords.code_prefix(code)
        with self._db() as con:
            cr = con.execute("SELECT * FROM recovery_codes WHERE user_id=? AND prefix=? AND used=0",
                             (row["id"], prefix)).fetchone() if prefix else None
        if cr is None:
            passwords.dummy_verify(code or "")
            self._fail(row["id"])
            raise bad
        if not passwords.verify_code(code, cr["code_hash"]):
            self._fail(row["id"])
            raise bad
        err = passwords.check_policy(new_password, row["email"], row["full_name"])
        if err:
            raise AccountError("password", err)                 # the code is not used up by a weak new password
        with self._db() as con:
            took = con.execute("UPDATE recovery_codes SET used=? WHERE user_id=? AND prefix=? AND used=0",
                               (self._now(), row["id"], prefix)).rowcount
            if took != 1:                                       # another attempt used this code a moment ago
                raise bad
            self._set_password(con, row["id"], row, new_password)
            self._event(con, row["id"], "password_reset", "recovery code")
        self.end_all_sessions(row["id"])
        return self.get(row["id"])

    # -- sessions
    def create_session(self, uid: str, days: float = 0) -> str:
        """A new random token. days > 0 means 'remember me' for that long; 0 is for this run only."""
        token = secrets.token_urlsafe(32)
        now = self._now()
        remember = days > 0
        expires = now + (days * 86400 if remember else SESSION_ONLY_HOURS * 3600)
        with self._db() as con:
            con.execute("DELETE FROM sessions WHERE expires < ?", (now,))
            con.execute("INSERT INTO sessions(token_hash, user_id, created, expires, kind) VALUES (?,?,?,?,?)",
                        (_hash_token(token), uid, now, expires, "remember" if remember else "session"))
        return token

    def session_expiry(self, token: str) -> float:
        with self._db() as con:
            row = con.execute("SELECT expires FROM sessions WHERE token_hash=?", (_hash_token(token),)).fetchone()
        return row["expires"] if row else 0.0

    def resume(self, token: str) -> Account | None:
        if not token or len(token) > 200:
            return None
        now = self._now()
        with self._db() as con:
            row = con.execute("SELECT * FROM sessions WHERE token_hash=?", (_hash_token(token),)).fetchone()
            if row is None:
                return None
            if row["expires"] <= now:
                con.execute("DELETE FROM sessions WHERE token_hash=?", (row["token_hash"],))
                return None
            urow = con.execute("SELECT * FROM users WHERE id=?", (row["user_id"],)).fetchone()
        return self._acct(urow) if urow else None

    def end_session(self, token: str) -> None:
        if token:
            with self._db() as con:
                con.execute("DELETE FROM sessions WHERE token_hash=?", (_hash_token(token),))

    def end_all_sessions(self, uid: str, except_token: str = "") -> None:
        with self._db() as con:
            if except_token:
                con.execute("DELETE FROM sessions WHERE user_id=? AND token_hash<>?", (uid, _hash_token(except_token)))
            else:
                con.execute("DELETE FROM sessions WHERE user_id=?", (uid,))

    def log_out(self, uid: str, token: str) -> None:
        self.end_session(token)
        with self._db() as con:
            self._event(con, uid, "logout")

    # -- profile
    def update(self, uid: str, *, full_name: str | None = None, profile: dict | None = None,
               consent: dict | None = None, avatar: bool | None = None, onboarded: bool | None = None,
               stay_signed_in: str | None = None, cloud_state: str | None = None) -> Account:
        with self._db() as con:
            row = con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
            if row is None:
                raise AccountError("missing", "That account no longer exists.")
            sets: dict = {}
            if full_name is not None:
                sets["full_name"] = clean_name(full_name)
            try:
                cur_profile = json.loads(row["profile"] or "{}")
                cur_consent = json.loads(row["consent"] or "{}")
            except ValueError:
                cur_profile, cur_consent = {}, {}
            if consent is not None:
                cur_consent.update({k: v for k, v in consent.items() if isinstance(k, str)})
                sets["consent"] = json.dumps(cur_consent)
            if profile is not None:
                cur_profile.update(profile_options.clean_profile(profile))
            # height and weight are only kept while the person has allowed it
            if not cur_consent.get("body_data"):
                for k in profile_options.BODY_KEYS:
                    cur_profile.pop(k, None)
            if profile is not None or consent is not None:
                sets["profile"] = json.dumps(cur_profile)
            if avatar is not None:
                sets["avatar"] = int(bool(avatar))
            if onboarded is not None:
                sets["onboarded"] = int(bool(onboarded))
            if stay_signed_in is not None and stay_signed_in in STAY_CHOICES:
                sets["stay_signed_in"] = stay_signed_in
            if cloud_state is not None and cloud_state in CLOUD_STATES:
                sets["cloud_state"] = cloud_state
            if sets:
                con.execute("UPDATE users SET " + ", ".join(f"{k}=?" for k in sets) + " WHERE id=?",
                            (*sets.values(), uid))
                if "full_name" in sets or "profile" in sets or "consent" in sets:
                    self._event(con, uid, "profile")
        return self.get(uid)

    # -- history, export, deletion
    def events(self, uid: str, limit: int = 20) -> list[dict]:
        with self._db() as con:
            rows = con.execute("SELECT ts, kind, detail FROM events WHERE user_id=? ORDER BY id DESC LIMIT ?",
                               (uid, int(limit))).fetchall()
        return [{"time": r["ts"], "kind": r["kind"], "detail": r["detail"]} for r in rows]

    def export(self, uid: str) -> dict:
        """Everything this database holds about the person (never the password hash or tokens)."""
        acct = self.get(uid)
        if acct is None:
            return {}
        return {"id": acct.id, "email": acct.email, "full_name": acct.full_name, "created": acct.created,
                "last_login": acct.last_login, "signs_in_with_password": acct.has_password,
                "google_linked": acct.google_linked, "cloud_state": acct.cloud_state,
                "stay_signed_in_days": int(acct.stay_signed_in), "profile": acct.profile, "consent": acct.consent,
                "recovery_codes_left": self.recovery_codes_left(uid), "recent_activity": self.events(uid, 100)}

    def delete(self, uid: str) -> None:
        """Removes the account and everything the database holds about it (files are removed separately)."""
        with self._db() as con:
            con.execute("DELETE FROM events WHERE user_id=?", (uid,))
            con.execute("DELETE FROM users WHERE id=?", (uid,))      # sessions and recovery codes cascade
            if con.execute("SELECT value FROM meta WHERE key='owner_id'").fetchone() and \
                    self.get_meta("owner_id") == uid:
                con.execute("DELETE FROM meta WHERE key='owner_id'")
            if self.get_meta("last_email") and not con.execute("SELECT 1 FROM users").fetchone():
                con.execute("DELETE FROM meta WHERE key='last_email'")


_singleton: Accounts | None = None
_single_lock = threading.Lock()


def get() -> Accounts:
    """The shared database for this PC (data/accounts.db)."""
    global _singleton
    with _single_lock:
        if _singleton is None:
            _singleton = Accounts()
        return _singleton
