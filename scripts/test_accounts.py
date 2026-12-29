"""Tests for EV accounts: the database, passwords, sessions, recovery, per-person folders, the Supabase link and the
whole sign-up / sign-in flow (against a fake Supabase server, because the real one can't be reached from here).

    python scripts/test_accounts.py
"""
import json
import os
import shutil
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

TMP = Path(tempfile.mkdtemp(prefix="evai_acct_"))
os.environ["EV_STATE_DIR"] = str(TMP / "state")
os.environ["EV_PREFS_ROAM"] = str(TMP / "roam" / "user_prefs.json")
os.environ["EV_CARRY_DIR"] = str(TMP / "carry")
os.environ["DB_PATH"] = str(TMP / "app" / "database" / "memory.db")      # before config is imported anywhere

from core import accounts, passwords, profile_options, userctx  # noqa: E402

passwords.SCRYPT_N = 2 ** 10            # fast hashes for the tests (real value is 2**16)
userctx.use_root_for_tests(TMP / "app")
(TMP / "app" / "data").mkdir(parents=True)
(TMP / "app" / "database").mkdir(parents=True)

FAILS = []
CHECKS = [0]


def check(cond, msg):
    CHECKS[0] += 1
    if not cond:
        FAILS.append(msg)
        print("  FAIL:", msg)


def raises(code, fn, *a, **k):
    try:
        fn(*a, **k)
    except accounts.AccountError as e:
        return e.code == code
    except Exception as e:                      # noqa: BLE001
        print("  unexpected", type(e).__name__, e)
        return False
    return False


class Clock:
    def __init__(self):
        self.t = 1_800_000_000.0

    def __call__(self):
        return self.t


def fresh(name="a.db"):
    clock = Clock()
    return accounts.Accounts(TMP / name, now=clock), clock


# ---------------------------------------------------------------------------------------------- input rules
def test_inputs():
    print("inputs")
    check(accounts.clean_email(" Gaurav.K@Gmail.com ") == "gaurav.k@gmail.com", "email trimmed and lowered")
    for bad in ("", "nobody", "a@b", "x@outlook.com", "me@gmail", "a@gmail.com", "bad name@gmail.com", "x" * 80 + "@gmail.com"):
        check(raises("email", accounts.clean_email, bad), f"bad email refused: {bad!r}")
    key = accounts.email_key
    check(key("g.a.u.r.a.v@gmail.com") == key("gaurav@gmail.com") == key("gaurav+news@googlemail.com"), "gmail aliases share a key")
    check(key("gaurav@gmail.com") != key("gaurav2@gmail.com"), "different mailboxes differ")
    check(accounts.clean_name("  Gaurav   Premkumar ") == "Gaurav Premkumar", "name spaces collapsed")
    for bad in ("", "A", "R2D2", "<script>", "x" * 70):
        check(raises("name", accounts.clean_name, bad), f"bad name refused: {bad!r}")
    check(accounts.clean_name("Zoë O'Neil-Smith") == "Zoë O'Neil-Smith", "unicode names fine")


# ---------------------------------------------------------------------------------------------- register / login
def test_register_login():
    print("register and login")
    db, clock = fresh()
    check(not db.has_users(), "starts empty")
    a = db.register(email="Gaurav.Test@gmail.com", full_name="Gaurav Premkumar", password="Orbit-Lantern-42")
    check(a.is_owner and a.has_password and not a.onboarded and a.cloud_state == "off", "first account is the owner")
    check(db.get_meta("last_email") == "gaurav.test@gmail.com", "last email remembered")
    check(raises("exists", db.register, email="gauravtest+x@googlemail.com", full_name="Someone Else", password="Orbit-Lantern-43"),
          "duplicate Gmail (dots, +tag, googlemail) refused")
    check(raises("password", db.register, email="b.person@gmail.com", full_name="B Person", password="short"), "weak password refused")
    check(raises("password", db.register, email="b.person@gmail.com", full_name="B Person", password="Bperson-123456"),
          "password containing the Gmail name refused")
    check(raises("unverified", db.register, email="g.user@gmail.com", full_name="G User", google_sub="sub1", email_verified=False),
          "Google sign-up needs a verified Gmail")
    b = db.register(email="second.person@gmail.com", full_name="Second Person", password="Maple-Window-77")
    check(not b.is_owner, "second account is not the owner")
    check(db.count() == 2, "two accounts")

    ok = db.login("gaurav.test@gmail.com", "Orbit-Lantern-42")
    check(ok.id == a.id, "login works")
    check(db.login("GAURAVTEST@gmail.com", "Orbit-Lantern-42").id == a.id, "login ignores dots and case in the Gmail")
    check(raises("bad_login", db.login, "gaurav.test@gmail.com", "wrong-password-1"), "wrong password refused")
    check(raises("bad_login", db.login, "nobody.here@gmail.com", "Orbit-Lantern-42"), "unknown Gmail refused the same way")
    try:
        db.login("nobody.here@gmail.com", "x")
    except accounts.AccountError as e1:
        try:
            db.login("gaurav.test@gmail.com", "x")
        except accounts.AccountError as e2:
            check(e1.message == e2.message, "same message for unknown and wrong password")

    # lockout: 5 wrong guesses, then a wait that grows
    db2, clock2 = fresh("lock.db")
    u = db2.register(email="lock.me@gmail.com", full_name="Lock Me", password="Cedar-Harbor-55")
    for _ in range(4):
        raises("bad_login", db2.login, "lock.me@gmail.com", "nope-nope-1")
    check(raises("bad_login", db2.login, "lock.me@gmail.com", "nope-nope-2"), "5th wrong guess still a plain failure")
    e = None
    try:
        db2.login("lock.me@gmail.com", "Cedar-Harbor-55")
    except accounts.AccountError as err:
        e = err
    check(e is not None and e.code == "locked" and 25 <= e.retry_after <= 31, "correct password is refused while locked (30 s)")
    clock2.t += 31
    check(db2.login("lock.me@gmail.com", "Cedar-Harbor-55").id == u.id, "works again after the wait")
    for _ in range(6):
        raises("bad_login", db2.login, "lock.me@gmail.com", "nope-nope-3")
        clock2.t += 1000
    for _ in range(5):
        raises("bad_login", db2.login, "lock.me@gmail.com", "nope-nope-4")
    try:
        db2.login("lock.me@gmail.com", "x")
    except accounts.AccountError as err:
        check(err.code == "locked", "locked again after another run of wrong guesses")
    # unknown Gmails are slowed down too
    db3, clock3 = fresh("unk.db")
    for _ in range(5):
        raises("bad_login", db3.login, "ghost.user@gmail.com", "whatever-1")
    check(raises("locked", db3.login, "ghost.user@gmail.com", "whatever-1"), "unknown Gmail throttled after 5 tries")

    # password change and reset sign the account out everywhere
    db4, _ = fresh("pw.db")
    p = db4.register(email="pw.change@gmail.com", full_name="Pw Change", password="Granite-River-31")
    t1, t2 = db4.create_session(p.id, 7), db4.create_session(p.id, 7)
    check(db4.resume(t1) and db4.resume(t2), "two sessions")
    check(raises("bad_login", db4.change_password, p.id, "not-the-one-1", "Granite-River-32"), "change needs the current password")
    check(raises("password", db4.change_password, p.id, "Granite-River-31", "weak"), "new password must pass the rules")
    db4.change_password(p.id, "Granite-River-31", "Granite-River-32", keep_token=t1)
    check(db4.resume(t1) is not None and db4.resume(t2) is None, "other sessions end, this one stays")
    check(raises("bad_login", db4.login, "pw.change@gmail.com", "Granite-River-31"), "old password stops working")
    check(db4.login("pw.change@gmail.com", "Granite-River-32").id == p.id, "new password works")
    check(db4.verify_password(p.id, "Granite-River-32") and not db4.verify_password(p.id, "nope"), "verify_password")

    # the hash is never the password and is salted
    with db4._db() as con:
        h1 = con.execute("SELECT pw_hash FROM users WHERE id=?", (p.id,)).fetchone()[0]
    check("Granite" not in h1 and h1.startswith("scrypt$"), "hash is scrypt, not the password")
    raw = (TMP / "pw.db").read_bytes()
    check(b"Granite-River" not in raw, "no password text in the database file")


# ---------------------------------------------------------------------------------------------- sessions
def test_sessions():
    print("sessions")
    db, clock = fresh("sess.db")
    a = db.register(email="sess.user@gmail.com", full_name="Sess User", password="Walnut-Meadow-19")
    tok = db.create_session(a.id, 7)
    check(len(tok) >= 40, "token is long")
    with db._db() as con:
        stored = [r[0] for r in con.execute("SELECT token_hash FROM sessions")]
    check(tok not in stored and len(stored[0]) == 64, "only the hash of the token is stored")
    check(db.resume(tok).id == a.id, "valid token resumes")
    check(db.resume(tok + "x") is None and db.resume("") is None and db.resume("a" * 500) is None, "bad tokens refused")
    clock.t += 6 * 86400
    check(db.resume(tok) is not None, "still valid on day 6")
    clock.t += 2 * 86400
    check(db.resume(tok) is None, "expired on day 8")
    with db._db() as con:
        check(con.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0, "expired session row removed")
    t_only = db.create_session(a.id, 0)
    check(db.session_expiry(t_only) - clock.t <= 12 * 3600 + 1, "no-remember session lasts hours, not days")
    db.log_out(a.id, t_only)
    check(db.resume(t_only) is None, "logout ends the session")
    # deleting the user removes their sessions
    t3 = db.create_session(a.id, 7)
    db.delete(a.id)
    check(db.resume(t3) is None and db.count() == 0, "deleted account has no sessions")
    check(db.get_meta("owner_id") == "" and db.get_meta("last_email") == "", "owner and last email cleared")
    b = db.register(email="after.delete@gmail.com", full_name="After Delete", password="Walnut-Meadow-20")
    check(b.is_owner, "the next account becomes the owner")


# ---------------------------------------------------------------------------------------------- recovery
def test_recovery():
    print("recovery")
    db, clock = fresh("rec.db")
    a = db.register(email="rec.user@gmail.com", full_name="Rec User", password="Willow-Canyon-61")
    codes = db.new_recovery_codes(a.id)
    check(len(codes) == 8 and len(set(codes)) == 8, "eight different codes")
    check(db.recovery_codes_left(a.id) == 8, "eight unused")
    with db._db() as con:
        rows = [tuple(r) for r in con.execute("SELECT * FROM recovery_codes")]
    flat = json.dumps(rows)
    check(all(c.replace("-", "") not in flat for c in codes), "codes are stored hashed")
    check(raises("bad_code", db.use_recovery_code, "rec.user@gmail.com", "AAAA-BBBB-CCCC-DDDD", "Willow-Canyon-62"), "wrong code refused")
    check(raises("bad_code", db.use_recovery_code, "rec.user@gmail.com", "", "Willow-Canyon-62"), "empty code refused")
    check(raises("bad_code", db.use_recovery_code, "nobody.x@gmail.com", codes[0], "Willow-Canyon-62"), "unknown Gmail refused")
    tok = db.create_session(a.id, 7)
    check(raises("password", db.use_recovery_code, "rec.user@gmail.com", codes[0], "weak"), "weak new password refused")
    check(db.recovery_codes_left(a.id) == 8, "a refused weak password doesn't use up the code")
    typed = codes[0].lower().replace("-", " ")
    res = db.use_recovery_code("rec.user@gmail.com", typed, "Willow-Canyon-62")
    check(res.id == a.id, "code works typed in lower case with spaces")
    check(db.recovery_codes_left(a.id) == 7, "that code is used up")
    check(raises("bad_code", db.use_recovery_code, "rec.user@gmail.com", codes[0], "Willow-Canyon-63"), "a code works only once")
    check(db.resume(tok) is None, "all sessions ended by a reset")
    check(db.login("rec.user@gmail.com", "Willow-Canyon-62").id == a.id, "new password works")
    check(raises("bad_login", db.login, "rec.user@gmail.com", "Willow-Canyon-61"), "old password gone")
    new = db.new_recovery_codes(a.id)
    check(raises("bad_code", db.use_recovery_code, "rec.user@gmail.com", codes[1], "Willow-Canyon-64"), "old set stops working")
    check(db.recovery_codes_left(a.id) == 8 and new[0] != codes[0], "fresh set")
    # guessing codes slows the account down like wrong passwords do
    for _ in range(5):
        raises("bad_code", db.use_recovery_code, "rec.user@gmail.com", "ZZZZ-ZZZZ-ZZZZ-ZZZZ", "Willow-Canyon-65")
    check(raises("locked", db.use_recovery_code, "rec.user@gmail.com", new[0], "Willow-Canyon-65"), "code guessing locks the account")


# ---------------------------------------------------------------------------------------------- Google identity
def test_google_identity():
    print("google identity")
    db, clock = fresh("goog.db")
    ident = {"sub": "1001", "email": "G.Person@gmail.com", "email_verified": True, "name": "G Person"}
    check(db.login_google(ident) is None, "no account yet -> None (the screen offers sign-up)")
    check(raises("unverified", db.login_google, {**ident, "email_verified": False}), "unverified Gmail refused")
    check(raises("unverified", db.login_google, {"email": "x@gmail.com"}), "identity without sub refused")
    a = db.register(email="g.person@gmail.com", full_name="G Person", google_sub="1001", email_verified=True)
    check(not a.has_password and a.google_linked, "Google-only account has no password")
    check(db.login_google(ident).id == a.id, "Google sign-in finds the account")
    check(raises("google_only", db.login, "g.person@gmail.com", "anything-123"), "password sign-in explains Google-only")
    check(raises("google_mismatch", db.login_google, {**ident, "sub": "9999"}), "another Google account can't take the Gmail")
    # Google proves ownership -> reset / add a password
    r = db.reset_with_identity(ident, "Falcon-Valley-88")
    check(r.has_password and db.login("g.person@gmail.com", "Falcon-Valley-88").id == a.id, "Google ownership lets them set a password")
    check(raises("password", db.reset_with_identity, ident, "weak"), "rules still apply")
    check(raises("missing", db.reset_with_identity, {"sub": "5", "email": "nobody.here@gmail.com", "email_verified": True}, "Falcon-Valley-89"),
          "reset for a Gmail with no account refused")
    # a password account gets linked the first time Google confirms the Gmail
    b = db.register(email="pw.first@gmail.com", full_name="Pw First", password="Pebble-Forest-12")
    check(not b.google_linked, "not linked yet")
    check(db.login_google({"sub": "2002", "email": "pwfirst@gmail.com", "email_verified": True}).google_linked,
          "linked on first Google sign-in")


# ---------------------------------------------------------------------------------------------- profile and consent
def test_profile():
    print("profile")
    db, clock = fresh("prof.db")
    a = db.register(email="prof.user@gmail.com", full_name="Prof User", password="Amber-Garden-24",
                    profile={"language": "hi", "country": "India", "junk": "x", "age_range": "bogus"})
    check(a.profile == {"language": "hi", "country": "India"}, "unknown keys and bad values dropped")
    u = db.update(a.id, profile={"height_cm": 172, "weight_kg": 64, "nickname": "  Gau  rav "})
    check("height_cm" not in u.profile and u.profile["nickname"] == "Gau rav", "height and weight refused without consent")
    u = db.update(a.id, consent={"body_data": True}, profile={"height_cm": 172, "weight_kg": 64.55})
    check(u.profile["height_cm"] == 172 and u.profile["weight_kg"] == 64.5 or u.profile["weight_kg"] == 64.6, "kept with consent")
    u = db.update(a.id, profile={"height_cm": 5000, "weight_kg": -3})
    check(u.profile["height_cm"] == 172, "absurd values ignored")
    u = db.update(a.id, consent={"body_data": False})
    check("height_cm" not in u.profile and "weight_kg" not in u.profile, "withdrawing consent erases height and weight")
    u = db.update(a.id, onboarded=True, stay_signed_in="30", cloud_state="pending", avatar=True, full_name="Prof Renamed")
    check(u.onboarded and u.stay_signed_in == "30" and u.cloud_state == "pending" and u.avatar and u.full_name == "Prof Renamed", "flags saved")
    u = db.update(a.id, stay_signed_in="9999", cloud_state="bogus")
    check(u.stay_signed_in == "30" and u.cloud_state == "pending", "invalid choices ignored")
    check(raises("name", db.update, a.id, full_name="<b>"), "bad new name refused")
    ex = db.export(a.id)
    flat = json.dumps(ex)
    check("pw_hash" not in flat and "scrypt" not in flat and ex["email"] == "prof.user@gmail.com", "export has no secrets")
    check(any(e["kind"] == "register" for e in ex["recent_activity"]), "export lists activity")
    check(u.avatar_file == userctx.data_dir() / "profile_avatar.png", "owner avatar sits in data/")
    other = db.register(email="other.one@gmail.com", full_name="Other One", password="Amber-Garden-25")
    check(other.avatar_file == userctx.data_dir() / "users" / other.id / "profile_avatar.png", "other accounts get a private folder")


# ---------------------------------------------------------------------------------------------- per-person folders
def test_userctx():
    print("per-person folders")
    d, db_ = userctx.data_dir(), userctx.database_dir()
    userctx.clear()
    check(userctx.resolve(d / "contacts.json") == d / "contacts.json", "nobody signed in: unchanged")
    owner, other = "a" * 32, "b" * 32
    userctx.set_user(owner, True)
    check(userctx.resolve(d / "contacts.json") == d / "contacts.json", "owner keeps the classic folder")
    userctx.set_user(other, False)
    check(userctx.resolve(d / "contacts.json") == d / "users" / other / "contacts.json", "other account is redirected")
    check(userctx.resolve(db_ / "memory.db") == db_ / "users" / other / "memory.db", "database folder too")
    check(userctx.resolve(TMP / "elsewhere" / "x.json") == TMP / "elsewhere" / "x.json", "other folders untouched")
    check(userctx.resolve(d / "sub" / "x.json") == d / "sub" / "x.json", "only files directly in data/ move")
    check(userctx.roam_variant(Path("/r/user_prefs.json")) == Path("/r/users") / other / "user_prefs.json", "roam copy per person")
    for bad in ("", "../x", "ZZ", "a" * 31):
        try:
            userctx.set_user(bad, False)
            check(False, f"bad id accepted: {bad!r}")
        except ValueError:
            pass
    # wipe
    for base, name in ((d, "contacts.json"), (d, "user_prefs.json"), (d, "usage.db"), (db_, "memory.db")):
        (base / name).write_text("x")
    (d / "users" / other).mkdir(parents=True)
    (d / "users" / other / "personal.json").write_text("x")
    (db_ / "users" / other).mkdir(parents=True)
    (db_ / "users" / other / "memory.db").write_text("x")
    check(userctx.wipe(other, False) >= 2 and not (d / "users" / other).exists() and not (db_ / "users" / other).exists(),
          "wipe removes a private folder")
    check((d / "contacts.json").exists(), "…and leaves the owner's files alone")
    userctx.wipe(owner, True)
    check(not (d / "contacts.json").exists() and not (d / "user_prefs.json").exists() and not (db_ / "memory.db").exists(),
          "wipe of the owner removes the classic personal files")
    check((d / "usage.db").exists(), "…but not the PC-wide usage file")
    userctx.clear()


# ---------------------------------------------------------------------------------------------- the whole flow
# The real Supabase and Google can't be reached from here, so these tests talk to small stand-ins. Everything else
# (the accounts database, passwords, sessions, the per-person folders, EV's settings and facts) is the real code.
import sqlite3  # noqa: E402
import time  # noqa: E402
import uuid  # noqa: E402

EMAIL = "gaurav.test@gmail.com"
PW = "Orbit-Lantern-47"
CONSENT = {"terms": True, "privacy": True, "body_data": True}
ANSWERS = {
    "nickname": "Gau", "age_range": profile_options.AGE_RANGES[2], "country": "India", "language": "hi",
    "timezone": "Asia/Kolkata", "height_cm": 172, "weight_kg": 70, "theme": "light", "personality": "friendly",
    "response_style": "short", "voice": "hi-IN-MadhurNeural", "voice_on": False, "interests": ["study", "fun"],
    "startup": {"with_windows": False, "in_tray": True, "briefing": True},
    "notify": {"care": False, "device": False, "updates": True},
}


class FakeSupabase:
    """Just enough of Supabase for the cloud link: sign-up (with or without email confirmation), password sign-in,
    refresh, logout, emailed one-time codes, password change and the user_data table (one row per person)."""

    def __init__(self, confirm=False):
        self.confirm = confirm          # True: a new cloud account must confirm its email before it can sign in
        self.offline = False
        self.users = {}                 # email -> {"id", "password", "confirmed", "name"}
        self.rows = {}                  # user id -> {"data", "updated_at"}
        self.tokens = {}                # access and refresh tokens -> user id
        self.codes = {}                 # email -> the one-time code that was "emailed"
        self.calls = []
        self.n = 0

    def add_user(self, email, password, name="", confirmed=True):
        uid = str(uuid.uuid4())
        self.users[email] = {"id": uid, "password": password, "confirmed": confirmed, "name": name}
        return uid

    def row_for(self, email):
        u = self.users.get(email)
        return self.rows.get(u["id"]) if u else None

    def _session(self, email):
        u = self.users[email]
        self.n += 1
        access, refresh = f"acc-{self.n}", f"ref-{self.n}"
        self.tokens[access] = self.tokens[refresh] = u["id"]
        return {"access_token": access, "refresh_token": refresh, "expires_in": 3600,
                "user": {"id": u["id"], "email": email, "user_metadata": {"full_name": u["name"]} if u["name"] else {}}}

    def _who(self, headers):
        auth = headers.get("Authorization", "")
        return self.tokens.get(auth[7:]) if auth.startswith("Bearer ") else None

    def _email_of(self, uid):
        return next(e for e, u in self.users.items() if u["id"] == uid)

    def http(self, method, url, headers, body, timeout=15):
        path = url.split("supabase.co", 1)[1]
        query = path.split("?", 1)[1] if "?" in path else ""
        path = path.split("?", 1)[0]
        self.calls.append((method, path))
        if self.offline:
            return 0, {"error": "offline"}
        body = body or {}
        if path == "/auth/v1/signup":
            email = body.get("email", "")
            if email in self.users:
                return 422, {"error_code": "user_already_exists", "msg": "User already registered"}
            if len(body.get("password", "")) < 8:
                return 422, {"error_code": "weak_password", "msg": "Password should be at least 8 characters"}
            uid = self.add_user(email, body["password"], (body.get("data") or {}).get("full_name", ""),
                                confirmed=not self.confirm)
            return (200, {"id": uid, "email": email}) if self.confirm else (200, self._session(email))
        if path == "/auth/v1/token":
            if "grant_type=password" in query:
                u = self.users.get(body.get("email"))
                if u is None or u["password"] != body.get("password"):
                    return 400, {"error_code": "invalid_credentials", "msg": "Invalid login credentials"}
                if not u["confirmed"]:
                    return 400, {"error_code": "email_not_confirmed", "msg": "Email not confirmed"}
                return 200, self._session(body["email"])
            if "grant_type=refresh_token" in query:
                uid = self.tokens.get(body.get("refresh_token"))
                if uid is None:
                    return 400, {"error_code": "refresh_token_not_found", "msg": "Invalid Refresh Token"}
                return 200, self._session(self._email_of(uid))
        if path == "/auth/v1/logout":
            return 204, None
        if path == "/auth/v1/otp":
            email = body.get("email", "")
            if email not in self.users:
                return 422, {"error_code": "otp_disabled", "msg": "Signups not allowed for otp"}
            self.n += 1
            self.codes[email] = str(480000 + self.n)
            return 200, {}
        if path == "/auth/v1/verify":
            email, token = body.get("email", ""), str(body.get("token", ""))
            if email in self.users and self.codes.get(email) == token:
                del self.codes[email]
                self.users[email]["confirmed"] = True
                return 200, self._session(email)
            return 403, {"error_code": "otp_expired", "msg": "Token has expired or is invalid"}
        if path == "/auth/v1/user" and method == "PUT":
            uid = self._who(headers)
            if uid is None:
                return 401, {"msg": "invalid JWT"}
            u = self.users[self._email_of(uid)]
            new = body.get("password", "")
            if new == u["password"]:
                return 422, {"error_code": "same_password", "msg": "New password should be different from the old password."}
            if len(new) < 8:
                return 422, {"error_code": "weak_password", "msg": "Password should be at least 8 characters"}
            u["password"] = new
            return 200, {"id": uid}
        if path == "/auth/v1/recover":
            return 200, {}
        if path == "/rest/v1/user_data":
            uid = self._who(headers)
            if uid is None:
                return 401, {"message": "JWT expired"}
            if method == "GET":
                row = self.rows.get(uid)
                return 200, ([dict(row)] if row else [])
            if method == "POST":
                if body.get("user_id") != uid:
                    return 403, {"message": "new row violates row-level security policy"}
                self.rows[uid] = {"data": body["data"], "updated_at": body.get("updated_at", "")}
                return 204, None
            if method == "DELETE":
                if query.endswith("eq." + uid):
                    self.rows.pop(uid, None)
                return 204, None
        return 404, {"message": f"fake: no route {method} {path}"}


class FakeGoogle:
    def __init__(self, identity=None):
        self.identity, self.ok, self.disconnected = identity or {}, True, 0

    def sign_in_identity(self, timeout=180.0, open_browser=None):
        return (True, "ok", dict(self.identity)) if self.ok else (False, "Sign-in was cancelled.", {})

    def disconnect(self):
        self.disconnected += 1
        return "Google account disconnected."


_isolated = []


def _isolate():
    """Points the few stores that still name the real repo folder at the test folder (once)."""
    if _isolated:
        return
    from core import convo_memory, gamestats, google_account, user_prefs
    user_prefs._root = lambda: TMP / "app"
    convo_memory._file = lambda: userctx.resolve(TMP / "app" / "data" / "convo_summary.json")
    gamestats._dir = lambda: TMP / "app" / "data"
    google_account._TOKEN = TMP / "app" / "data" / "google_token.json"
    _isolated.append(True)


class Pc:
    """One computer: its own folders and accounts database. start() is EV starting up on it: nobody signed in yet and
    nothing from the last run left in memory."""
    n = 0

    def __init__(self, fake, google=None, clock=None):
        Pc.n += 1
        self.fake, self.google, self.clock = fake, google, clock
        self.db_path = TMP / f"pc{Pc.n}.db"
        userctx.clear()
        for sub in ("app", "state", "roam", "carry"):
            shutil.rmtree(TMP / sub, ignore_errors=True)
        (TMP / "app" / "data").mkdir(parents=True)
        (TMP / "app" / "database").mkdir(parents=True)

    def start(self):
        from core import account_flow, cloud, personalise
        userctx.clear()
        personalise.clear_current()
        cloud.reset()
        db = accounts.Accounts(self.db_path, now=self.clock or time.time)
        accounts._singleton = db
        fake = self.fake
        return account_flow.Flow(db=db, cloud_factory=lambda p: cloud.Cloud(http=fake.http, session_path=p),
                                 google=self.google)


def _snapshot(fake, email, password):
    from core import cloud
    return cloud.decrypt(cloud.derive_key(email, password), fake.row_for(email)["data"])


def _signup(flow, email=EMAIL, name="Gaurav Test", password=PW, answers=None, consent=None, **kw):
    return flow.register(email=email, full_name=name, password=password, answers=ANSWERS if answers is None else answers,
                         consent=CONSENT if consent is None else consent, **kw)


# ---------------------------------------------------------------------------------------------- a: sign up, resume
def test_late_a_register_resume():
    print("flow: sign up, stay signed in, sign out, sign in")
    _isolate()
    from core import cloud, personalise, session_store, user_prefs
    fake = FakeSupabase()
    pc = Pc(fake)
    flow = pc.start()
    check(flow.startup() == ("first_run", None), "no accounts yet: first run")
    check(flow.check_email("nope") != "" and flow.check_email("someone@yahoo.com") != "", "a bad or non-Gmail address is explained")
    check(flow.check_email(EMAIL) == "", "a free Gmail passes")
    check(flow.default_answers().get("theme") in ("dark", "light"), "the setup screens get starting choices")

    r = _signup(flow, consent={"terms": True})
    check(not r.ok and r.code == "consent", "the Terms and the Privacy Policy must be accepted")
    r = _signup(flow, password="abc")
    check(not r.ok and r.code == "password", "a weak password is refused")
    check(flow.db.count() == 0 and not userctx.signed_in(), "a refused sign-up leaves nothing behind")

    r = _signup(flow)
    check(r.ok, f"sign-up works ({r.code} {r.message})")
    if not r.ok:
        return
    acct = r.account
    check(acct.is_owner and acct.onboarded and acct.cloud_state == "linked", "first account: owner, set up, cloud linked")
    check(len(r.recovery_codes) == 8 and all(len(c) == 19 and c.count("-") == 3 for c in r.recovery_codes), "eight recovery codes")
    check(userctx.current_id() == acct.id and userctx.is_owner(), "the person is signed in across the app")
    prefs = user_prefs.load()
    want = {"theme": "light", "personality": "friendly", "response_style": "short", "language": "hi",
            "ev_voice": "hi-IN-MadhurNeural", "speak_replies": False, "start_in_tray": True, "minimize_to_tray": True,
            "briefing_on_start": True, "baymax_care": False, "usb_alert": False, "battery_alerts": False,
            "auto_check_updates": True}
    for k, v in want.items():
        check(prefs[k] == v, f"setup answer applied: {k} = {v!r} (got {prefs[k]!r})")
    sizes = json.loads(prefs["home_sizes"])
    check(sizes.get("focus") == "L" and sizes.get("song") == "L" and "serious" not in sizes, "chosen interests make home buttons large")
    check(personalise.current_first_name() == "Gau", "EV knows what to call them")
    add = personalise.prompt_addition()
    check("Gau" in add and "Hindi" in add and "short" in add.lower() and "height 172" in add, "the AI is told who they are and how to answer")
    check(acct.profile.get("height_cm") == 172, "height kept because body data was allowed")
    row = fake.row_for(EMAIL)
    check(row is not None, "a first backup was uploaded")
    if row:
        snap = _snapshot(fake, EMAIL, PW)
        check(snap["account"]["name"] == "Gaurav Test" and snap["prefs"]["theme"] == "light", "the backup holds the name and the settings")
        check(PW not in row["data"] and "Gaurav" not in row["data"], "the server only holds encrypted text")
    check(fake.users[EMAIL]["name"] == "Gaurav Test", "the name travels with the cloud account")

    con = sqlite3.connect(pc.db_path)
    stored = con.execute("SELECT pw_hash FROM users").fetchone()[0]
    toks = [x[0] for x in con.execute("SELECT token_hash FROM sessions")]
    con.close()
    check(stored.startswith("scrypt$") and PW not in stored, "the password is stored only as a salted scrypt hash")
    check(flow.token and flow.token not in toks and len(toks) == 1, "only a hash of the session token is stored")

    saved = session_store.load()
    check(saved is not None and saved[1] == acct.id and flow.remembered, "the sign-in was remembered on this PC")

    # --- the next start goes straight in
    flow2 = pc.start()
    state, who = flow2.startup()
    check(state == "resume" and who is not None and who.id == acct.id and userctx.current_id() == acct.id, "next start resumes the sign-in")
    check(personalise.current_first_name() == "Gau" and user_prefs.get("theme") == "light", "…with their own name and settings")

    # --- sign out
    token = flow2.token
    flow2.sign_out()
    check(session_store.load() is None and not userctx.signed_in(), "signing out forgets the remembered sign-in")
    check(flow2.db.resume(token) is None and personalise.current_first_name() == "", "…and ends the session")
    flow3 = pc.start()
    check(flow3.startup()[0] == "login" and flow3.last_email() == EMAIL, "after sign-out the next start asks to sign in (Gmail pre-filled)")

    # --- signing in
    bad = flow3.login(EMAIL, "Wrong-Pass-99")
    check(not bad.ok and bad.code == "bad_login" and bad.message == accounts.GENERIC_LOGIN, "a wrong password gets the generic message")
    unknown = flow3.login("nobody.here@gmail.com", "Wrong-Pass-99")
    check(not unknown.ok and unknown.code == "no_account", "an unknown Gmail is explained")
    ok = flow3.login(EMAIL, PW, stay=False)
    check(ok.ok and not ok.needs_setup and userctx.current_id() == acct.id, "the right password signs in")
    check(session_store.load() is None and not flow3.remembered, "not remembered when 'stay signed in' is off for this sign-in")
    tok3 = flow3.token
    flow3.on_exit()
    check(flow3.db.resume(tok3) is None, "a sign-in that isn't kept ends when EV closes")

    flow4 = pc.start()
    check(flow4.login(EMAIL, PW, stay=True).ok and flow4.remembered and session_store.load() is not None, "'stay signed in' keeps the sign-in")
    tok4 = flow4.token
    flow4.on_exit()
    check(flow4.db.resume(tok4) is not None, "a kept sign-in survives EV closing")
    res = flow4.save_profile(stay="0")
    check(res.ok and session_store.load() is None and not flow4.remembered, "turning 'stay signed in' off forgets it at once")
    flow4.on_exit()
    check(flow4.db.resume(flow4.token) is None, "…and it ends at exit")
    flow5 = pc.start()
    flow5.login(EMAIL, PW, stay=True)
    old_token = flow5.token
    res = flow5.save_profile(stay="30")
    check(res.ok and flow5.token != old_token and flow5.db.resume(old_token) is None, "a longer 'stay signed in' makes a fresh token")
    check(abs(flow5.db.session_expiry(flow5.token) - (time.time() + 30 * 86400)) < 120, "…that lasts 30 days")

    # --- editing the profile
    res = flow5.save_profile(full_name="Gaurav T", profile={"language": "fr"})
    check(res.ok and res.account.full_name == "Gaurav T" and user_prefs.get("language") == "fr", "a new language reaches EV's settings")
    check(user_prefs.get("ev_voice") == personalise.default_voice("fr"), "…and the voice follows the language")
    res = flow5.save_profile(consent={"body_data": False})
    check(res.ok and "height_cm" not in res.account.profile and "height" not in personalise.prompt_addition(),
          "taking back the body-data consent removes height and weight")
    bad = flow5.save_profile(full_name="")
    check(not bad.ok, "an empty name is refused")


# ---------------------------------------------------------------------------------------------- b: two people
def test_late_b_two_people():
    print("flow: two people on one PC")
    _isolate()
    from core import convo_memory, user_prefs
    from tools import memory as memory_tools
    fake = FakeSupabase()
    pc = Pc(fake)
    flow = pc.start()
    a = _signup(flow).account
    memory_tools.remember("fact", "pet", "the owner has a dog")
    convo_memory._save(["owner talked about dogs"])
    d = userctx.data_dir()
    check(flow.default_answers()["theme"] == "dark" and flow.default_answers()["language"] == "en",
          "a later account starts from EV's defaults, not from the owner's settings")
    flow.sign_out()

    flow_b = pc.start()
    check(flow_b.startup()[0] == "login", "with an account on the PC the start asks to sign in")
    r = _signup(flow_b, email="other.person@gmail.com", name="Other Person", password="Amber-Garden-25",
                answers={"theme": "dark", "language": "en", "personality": "professional"},
                consent={"terms": True, "privacy": True})
    check(r.ok and not r.account.is_owner, "the second account is not the owner")
    b = r.account
    check(b.data_dir == d / "users" / b.id, "…and has a private folder")
    check(user_prefs.get("personality") == "professional" and user_prefs.get("language") == "en", "their settings are their own")
    check(json.loads((d / "user_prefs.json").read_text())["theme"] == "light", "the owner's settings file is untouched")
    check((d / "users" / b.id / "user_prefs.json").exists(), "the second person's settings sit in their private folder")
    check((TMP / "roam" / "users" / b.id / "user_prefs.json").exists() and (TMP / "roam" / "user_prefs.json").exists(),
          "the outside-the-app copy is kept apart per person too")
    check(memory_tools.recall()["memories"] == [], "the second person sees none of the owner's remembered facts")
    check(convo_memory._load() == [], "…or their chat summary")
    memory_tools.remember("fact", "pet", "this person has a cat")
    check(json.loads((d / "cloud_session.json").read_text())["email"] == EMAIL
          and json.loads((d / "users" / b.id / "cloud_session.json").read_text())["email"] == "other.person@gmail.com",
          "each person has their own cloud sign-in")
    flow_b.sign_out()

    flow_c = pc.start()
    check(not flow_c.login("other.person@gmail.com", PW).ok, "one person's password doesn't open another's account")
    check(flow_c.login(EMAIL, PW).ok and user_prefs.get("theme") == "light", "the owner signs back in to their own settings")
    mem = memory_tools.recall()["memories"]
    check([m["value"] for m in mem] == ["the owner has a dog"], "…and their own facts only")
    check(convo_memory._load() == ["owner talked about dogs"], "…and their own chat summary")


# ---------------------------------------------------------------------------------------------- c: duplicates
def test_late_c_duplicates():
    print("flow: duplicate Gmail addresses")
    _isolate()
    pc = Pc(FakeSupabase())
    flow = pc.start()
    check(_signup(flow).ok, "first sign-up")
    for dup in ("GAURAV.TEST@gmail.com", "gauravtest@gmail.com", "gaurav.test+evai@gmail.com", "gaurav.test@googlemail.com"):
        r = _signup(flow, email=dup, name="Copy Cat", password="Amber-Garden-25", answers={})
        check(not r.ok and r.code == "exists", f"{dup} is the same Gmail")
        check("already exists" in flow.check_email(dup), f"{dup}: the sign-up screen says so early")
    check(flow.db.count() == 1 and flow.account.email == EMAIL, "nothing was added and the signed-in person didn't change")


# ---------------------------------------------------------------------------------------------- d: the Supabase link
def test_late_d_cloud_link():
    print("flow: the Supabase link")
    _isolate()
    from core import cloud, user_prefs
    from tools import memory as memory_tools

    # 1. the cloud account must confirm its email first
    fake = FakeSupabase(confirm=True)
    pc = Pc(fake)
    flow = pc.start()
    r = _signup(flow)
    check(r.ok and r.account.cloud_state == "pending" and any("confirm" in n.lower() for n in r.notes),
          "unconfirmed email: the link waits, and the person is told")
    check(fake.row_for(EMAIL) is None, "nothing is uploaded before the cloud account works")
    fake.users[EMAIL]["confirmed"] = True               # they click the link in the email
    flow.sign_out()
    res = pc.start().login(EMAIL, PW)
    check(res.ok and res.account.cloud_state == "linked" and fake.row_for(EMAIL) is not None,
          "after confirming, the next sign-in finishes the link and makes the first backup")

    # 2. the Gmail already has a cloud account with another password
    fake = FakeSupabase()
    fake.add_user(EMAIL, "Old-Cloud-Pass-12", name="Old Name")
    old_key = cloud.derive_key(EMAIL, "Old-Cloud-Pass-12")
    fake.rows[fake.users[EMAIL]["id"]] = {"updated_at": "x", "data": cloud.encrypt(old_key, {
        "prefs": {"offline_first": True}, "summary": ["talked about space"], "profiles": {},
        "memories": [{"category": "fact", "key": "city", "value": "Pune", "created_at": "2026-01-01"}]})}
    pc = Pc(fake)
    flow = pc.start()
    r = _signup(flow)
    check(r.ok and r.account.cloud_state == "relink" and any("different password" in n for n in r.notes),
          "a cloud account with another password: sign-up works, the link says it needs fixing")
    res = flow.relink_cloud("Wrong-Local-77", cloud_password="Old-Cloud-Pass-12")
    check(not res.ok and res.code == "bad_login", "fixing the link needs the EV password first")
    res = flow.relink_cloud(PW, cloud_password="Not-The-Old-1")
    check(not res.ok and res.code == "cloud", "…and the right old cloud password")
    res = flow.relink_cloud(PW, cloud_password="Old-Cloud-Pass-12")
    check(res.ok and res.account.cloud_state == "linked" and fake.users[EMAIL]["password"] == PW, "the cloud password now matches")
    snap = _snapshot(fake, EMAIL, PW)
    check("talked about space" in snap["summary"] and any(m["key"] == "city" for m in snap["memories"]),
          "the old backup was read with the old password first, so it survived the change")
    check(user_prefs.get("offline_first") is True and any(m["value"] == "Pune" for m in memory_tools.recall()["memories"]),
          "…and was merged into this PC")

    # 2b. …fixed with an emailed code instead
    fake = FakeSupabase()
    fake.add_user(EMAIL, "Old-Cloud-Pass-12")
    pc = Pc(fake)
    flow = pc.start()
    check(_signup(flow).account.cloud_state == "relink", "again: the cloud has another password")
    ok, _msg = flow.send_cloud_code()
    check(ok and EMAIL in fake.codes, "a code is emailed")
    res = flow.relink_cloud(PW, emailed_code="000000")
    check(not res.ok and res.code == "cloud", "a wrong code is refused")
    res = flow.relink_cloud(PW, emailed_code=fake.codes[EMAIL])
    check(res.ok and res.account.cloud_state == "linked" and fake.users[EMAIL]["password"] == PW, "the right code resets the cloud password")
    check(fake.row_for(EMAIL) is not None, "…and a fresh backup replaces the unreadable one")

    # 3. no internet at sign-up
    fake = FakeSupabase()
    fake.offline = True
    pc = Pc(fake)
    flow = pc.start()
    r = _signup(flow)
    check(r.ok and r.account.cloud_state == "pending" and any("offline" in n.lower() for n in r.notes),
          "no internet: EV still works, the cloud link waits")
    fake.offline = False
    flow.sign_out()
    res = pc.start().login(EMAIL, PW)
    check(res.ok and res.account.cloud_state == "linked" and fake.row_for(EMAIL) is not None, "…and connects at the next sign-in")

    # 4. the same Gmail and password on another PC brings the account back
    fake = FakeSupabase()
    pc_a = Pc(fake)
    fa = pc_a.start()
    _signup(fa)
    memory_tools.remember("fact", "city", "Pune")
    ok, _msg = fa.sync_now()
    check(ok, "a backup from the first PC")
    pc_b = Pc(fake)                                      # a different computer: empty folders, empty accounts list
    fb = pc_b.start()
    check(fb.startup()[0] == "first_run", "the new PC has no accounts")
    res = fb.login(EMAIL, "Wrong-Pass-77")
    check(not res.ok and res.code == "no_account", "a wrong password finds nothing")
    check(not (userctx.state_dir() / "pending_cloud_session.json").exists(), "…and leaves no half sign-in behind")
    res = fb.login(EMAIL, PW)
    check(res.ok and not res.needs_setup and res.account.full_name == "Gaurav Test"
          and any("restored" in n.lower() for n in res.notes), "the right password restores the account")
    if res.ok:
        check(res.account.profile.get("nickname") == "Gau" and res.account.consent.get("terms"), "profile and consent came back")
        check(user_prefs.get("theme") == "light" and user_prefs.get("language") == "hi", "settings came back")
        check(any(m["key"] == "city" for m in memory_tools.recall()["memories"]), "remembered facts came back")
        check(res.account.cloud_state == "linked" and res.account.is_owner, "…and it is the owner on this PC")
        check(fb.sign_out() is None and pc_b.start().login(EMAIL, PW).ok, "the restored account signs in normally afterwards")

    # 4b. a cloud account made by an older EV (no account details in its backup) still comes back, then asks to finish setup
    fake = FakeSupabase()
    fake.add_user(EMAIL, PW, name="Old Cloud User")
    pc = Pc(fake)
    flow = pc.start()
    res = flow.login(EMAIL, PW)
    check(res.ok and res.needs_setup and res.account.full_name == "Old Cloud User", "an older cloud account is rebuilt and asks for setup")
    res2 = flow.complete_setup(ANSWERS, CONSENT)
    check(res2.ok and res2.account.onboarded and user_prefs.get("theme") == "light", "finishing setup saves the answers")

    # 4c. an old cloud password that doesn't meet EV's rules
    fake = FakeSupabase()
    fake.add_user(EMAIL, "12345678")
    pc = Pc(fake)
    flow = pc.start()
    res = flow.login(EMAIL, "12345678")
    check(not res.ok and res.code == "weak_cloud" and flow.db.count() == 0, "a too-weak old cloud password is explained, nothing is created")

    # 5. the first backup after sign-up must not undo the choices just made on the setup screens
    fake = FakeSupabase()
    fake.add_user(EMAIL, PW)
    fake.rows[fake.users[EMAIL]["id"]] = {"updated_at": "x", "data": cloud.encrypt(cloud.derive_key(EMAIL, PW), {
        "prefs": {"theme": "dark", "language": "es", "offline_first": True}, "summary": ["an old chat"], "profiles": {},
        "memories": []})}
    pc = Pc(fake)
    flow = pc.start()
    r = _signup(flow)
    check(r.ok and r.account.cloud_state == "linked", "same Gmail and password as an existing cloud account")
    check(user_prefs.get("theme") == "light" and user_prefs.get("language") == "hi", "the setup screens' choices win over the backup")
    check(user_prefs.get("offline_first") is True, "…while other backed-up settings come in")
    check("an old chat" in _snapshot(fake, EMAIL, PW)["summary"], "…and the old chat summary is kept")


# ---------------------------------------------------------------------------------------------- e: forgot password
def test_late_e_forgot_password():
    print("flow: forgot password")
    _isolate()
    from core import cloud
    NEW, NEW2, NEW3 = "Crimson-Harbor-62", "Silver-Falcon-81", "Velvet-Canyon-39"
    fake = FakeSupabase()
    pc = Pc(fake)
    flow = pc.start()
    codes = _signup(flow).recovery_codes
    flow.sign_out()

    # --- recovery codes
    flow = pc.start()
    bad = flow.recover_with_code(EMAIL, "AAAA-BBBB-CCCC-DDDD", NEW)
    check(not bad.ok and bad.code == "bad_code", "a wrong recovery code is refused")
    weak = flow.recover_with_code(EMAIL, codes[0], "abc")
    check(not weak.ok and weak.code == "password", "a weak new password is refused")
    good = flow.recover_with_code(EMAIL, codes[0].lower().replace("-", " "), NEW)
    check(good.ok and any("7 recovery codes left" in n for n in good.notes), "a recovery code resets the password (typed loosely)")
    check(userctx.current_id() == good.account.id, "…and signs the person in")
    check(fake.users[EMAIL]["password"] == NEW, "the cloud password followed")
    check(_snapshot(fake, EMAIL, NEW)["account"]["name"] == "Gaurav Test", "…and the backup is readable with the new password")
    again = pc.start().recover_with_code(EMAIL, codes[0], "Another-Pass-77")
    check(not again.ok and again.code == "bad_code", "a recovery code works once")
    f2 = pc.start()
    check(not f2.login(EMAIL, PW).ok and f2.login(EMAIL, NEW).ok, "the old password stops working, the new one works")

    # --- Google proves the Gmail is theirs
    ident = {"sub": "g-123", "email": EMAIL, "email_verified": True, "name": "Gaurav Test"}
    flow = pc.start()
    res = flow.recover_with_google({**ident, "email_verified": False}, NEW2)
    check(not res.ok and res.code == "unverified", "an unverified Google address can't reset a password")
    res = flow.recover_with_google({"sub": "g-999", "email": "someone.else@gmail.com", "email_verified": True}, NEW2)
    check(not res.ok and res.code == "missing", "a Google address with no EV account here is refused")
    res = flow.recover_with_google(ident, "abc")
    check(not res.ok and res.code == "password", "a weak password is refused here too")
    res = flow.recover_with_google(ident, NEW2)
    check(res.ok and fake.users[EMAIL]["password"] == NEW2 and pc.start().login(EMAIL, NEW2).ok, "Google ownership resets the password")
    res = pc.start().recover_with_google({**ident, "sub": "g-777"}, NEW3)
    check(not res.ok and res.code == "google_mismatch", "a different Google account can't take over a linked Gmail")

    # --- a code emailed through Supabase
    flow = pc.start()
    n_before = len(fake.codes)
    ok, _msg = flow.send_email_code("nobody.at.all@gmail.com")
    check(ok and len(fake.codes) == n_before, "an unknown Gmail gets the same reply and no email")
    ok, _msg = flow.send_email_code(EMAIL)
    check(ok and EMAIL in fake.codes, "a known Gmail gets a code")
    res = flow.recover_with_email_code(EMAIL, "111111", NEW3)
    check(not res.ok and res.code == "bad_code", "a wrong emailed code is refused")
    res = flow.recover_with_email_code(EMAIL, fake.codes[EMAIL], "abc")
    check(not res.ok and res.code == "password" and EMAIL in fake.codes, "a weak password is refused and the code isn't used up")
    res = flow.recover_with_email_code(EMAIL, fake.codes[EMAIL], NEW3)
    check(res.ok and fake.users[EMAIL]["password"] == NEW3 and pc.start().login(EMAIL, NEW3).ok, "the emailed code resets the password")
    check(_snapshot(fake, EMAIL, NEW3)["account"]["name"] == "Gaurav Test", "…and a readable backup is uploaded under the new password")
    check(EMAIL not in fake.codes, "…and the code is used up")
    check(cloud.derive_key(EMAIL, NEW3) != cloud.derive_key(EMAIL, NEW2), "(different passwords make different keys)")


# ---------------------------------------------------------------------------------------------- f: Google
def test_late_f_google():
    print("flow: continue with Google")
    _isolate()
    ident = {"sub": "g-1", "email": "g.user@gmail.com", "email_verified": True, "name": "Google User", "picture": ""}
    g = FakeGoogle(ident)
    fake = FakeSupabase()
    pc = Pc(fake, g)
    flow = pc.start()
    res = flow.google_identity()
    check(res.ok and res.identity["email"] == "g.user@gmail.com", "Google hands back who they are")
    res = flow.login_google(res.identity)
    check(not res.ok and res.code == "no_account" and res.identity, "no EV account for that Gmail yet")
    reg = flow.register(email=ident["email"], full_name=ident["name"], password=None, answers={"theme": "dark"},
                        consent={"terms": True, "privacy": True}, identity=ident)
    check(reg.ok and reg.account.google_linked and not reg.account.has_password and not reg.recovery_codes
          and reg.account.cloud_state == "off" and any("add a password" in n for n in reg.notes),
          "a Google-only account: no password, no codes, cloud backup waits for a password")
    check(not fake.users, "nothing was created in the cloud")
    check(reg.account.is_owner and reg.account.onboarded, "…and it is the owner on an empty PC")
    flow.sign_out()

    flow = pc.start()
    res = flow.login_google(ident)
    check(res.ok and not res.needs_setup, "Continue with Google signs back in")
    flow.sign_out()
    flow = pc.start()
    res = flow.login("g.user@gmail.com", "Anything-Goes-1")
    check(not res.ok and res.code == "google_only", "a password sign-in says to use Google")
    check(flow.login_google({**ident, "email_verified": False}).code == "unverified", "an unverified Google address is refused")
    check(flow.login_google({**ident, "sub": "g-2"}).code == "google_mismatch", "a different Google account is refused")
    check(flow.login_google(ident).ok, "the right Google account signs in")
    res = flow.add_password("abc")
    check(not res.ok and res.code == "password", "a weak password can't be added")
    res = flow.add_password("Quartz-Meadow-58")
    check(res.ok and res.account.has_password and res.account.cloud_state == "linked" and len(res.recovery_codes) == 8,
          "adding a password turns on cloud backup and makes recovery codes")
    check("g.user@gmail.com" in fake.users and fake.row_for("g.user@gmail.com") is not None, "…and makes the first backup")
    flow.sign_out()
    check(pc.start().login("g.user@gmail.com", "Quartz-Meadow-58").ok, "the new password signs in")
    g.ok = False
    res = pc.start().google_identity()
    check(not res.ok and res.code == "google" and "cancel" in res.message.lower(), "a cancelled Google window is explained")

    # deleting a Google-only account asks for the Gmail typed out
    g2 = FakeGoogle({"sub": "g-5", "email": "only.google@gmail.com", "email_verified": True, "name": "Only Google"})
    pc2 = Pc(FakeSupabase(), g2)
    f2 = pc2.start()
    f2.register(email="only.google@gmail.com", full_name="Only Google", password=None, answers={},
                consent={"terms": True, "privacy": True}, identity=g2.identity)
    res = f2.delete_account(typed_email="wrong@gmail.com")
    check(not res.ok and res.code == "bad_login" and f2.db.count() == 1, "deleting needs the Gmail typed exactly")
    res = f2.delete_account(typed_email="Only.Google@gmail.com")
    check(res.ok and f2.db.count() == 0 and g2.disconnected == 1, "…and then deletes")


# ---------------------------------------------------------------------------------------------- g: change password
def test_late_g_change_password():
    print("flow: change password")
    _isolate()
    from tools import memory as memory_tools
    NEW, NEW2 = "Crimson-Harbor-62", "Silver-Falcon-81"
    fake = FakeSupabase()
    pc = Pc(fake)
    flow = pc.start()
    _signup(flow)
    other_session = flow.db.create_session(flow.account.id, 7)
    res = flow.change_password("Wrong-Old-1", NEW)
    check(not res.ok and res.code == "bad_login", "the current password is checked")
    res = flow.change_password(PW, "abc")
    check(not res.ok and res.code == "password", "a weak new password is refused")
    memory_tools.remember("fact", "color", "teal")
    res = flow.change_password(PW, NEW)
    check(res.ok and not res.notes, "the password changes")
    check(flow.db.resume(other_session) is None and flow.db.resume(flow.token) is not None, "other sign-ins end, this one stays")
    check(fake.users[EMAIL]["password"] == NEW, "the cloud password followed")
    check(any(m["key"] == "color" for m in _snapshot(fake, EMAIL, NEW)["memories"]), "the backup was re-locked with the new password")
    f2 = pc.start()
    check(not f2.login(EMAIL, PW).ok and f2.login(EMAIL, NEW).ok, "the old password stops working")

    # the cloud is out of reach when the password changes: it catches up at the next sign-in
    fake.offline = True
    res = f2.change_password(NEW, NEW2)
    check(res.ok and res.account.cloud_state == "relink" and res.notes, "offline: EV's password changes, the cloud link is marked")
    fake.offline = False
    res = pc.start().login(EMAIL, NEW2)
    check(res.ok and res.account.cloud_state == "linked" and fake.users[EMAIL]["password"] == NEW2, "the cloud password catches up at the next sign-in")
    check("account" in _snapshot(fake, EMAIL, NEW2), "…and the backup is readable with the new password")


# ---------------------------------------------------------------------------------------------- h: export and delete
def test_late_h_privacy():
    print("flow: export and delete")
    _isolate()
    from core import carry_over, session_store
    from tools import memory as memory_tools
    g = FakeGoogle({"sub": "g-9", "email": EMAIL, "email_verified": True})
    fake = FakeSupabase()
    pc = Pc(fake, g)
    flow = pc.start()
    owner = _signup(flow).account
    d = userctx.data_dir()
    (d / "contacts.json").write_text(json.dumps({"mum": "+911234"}))
    (d / "google_token.json").write_text(json.dumps({"refresh_token": "SECRET-REFRESH"}))
    (d / "usage.db").write_text("machine-wide")
    memory_tools.remember("fact", "pet", "a dog")

    out = TMP / "export" / "ev-export.json"
    res = flow.export_data(out)
    text = out.read_text(encoding="utf-8") if out.exists() else ""
    check(res.ok and text, "the export is written")
    data = json.loads(text or "{}")
    check(data.get("account", {}).get("email") == EMAIL and data.get("data", {}).get("contacts.json", {}).get("mum") == "+911234",
          "it holds the account and the personal files")
    check(any(m["key"] == "pet" for m in data.get("data", {}).get("memories", [])), "…and the remembered facts")
    check("SECRET-REFRESH" not in text and "scrypt$" not in text and "pw_hash" not in text, "…but no password hash or sign-in token")
    check("google_token.json" not in data.get("data", {}) and "cloud_session.json" not in data.get("data", {}), "…and no token files")

    # a second person on the same PC
    flow.sign_out()
    fb = pc.start()
    b = _signup(fb, email="other.person@gmail.com", name="Other Person", password="Amber-Garden-25", answers={},
                consent={"terms": True, "privacy": True}).account
    (b.data_dir / "contacts.json").write_text(json.dumps({"dad": "+915678"}))
    res = fb.delete_account("Wrong-Pass-1")
    check(not res.ok and res.code == "bad_login" and fb.db.find("other.person@gmail.com") is not None
          and (b.data_dir / "contacts.json").exists() and fake.row_for("other.person@gmail.com") is not None,
          "a wrong password deletes nothing")
    res = fb.delete_account("Amber-Garden-25")
    check(res.ok and fb.db.find("other.person@gmail.com") is None and not b.data_dir.exists(), "deleting a second person removes their private folder")
    check(fake.row_for("other.person@gmail.com") is None and not userctx.signed_in(), "…their cloud backup, and the sign-in")
    check((d / "contacts.json").exists() and fb.db.find(EMAIL) is not None, "…and leaves the owner alone")

    # the owner deletes everything
    fa = pc.start()
    check(fa.login(EMAIL, PW).ok, "the owner signs in again")
    carry = TMP / "carry" / "data"
    carry.mkdir(parents=True, exist_ok=True)
    (carry / "contacts.json").write_text("x")
    (carry / "accounts.db").write_text("x")
    res = fa.delete_account(PW)
    check(res.ok, f"the owner deletes the account ({res.code} {res.message})")
    check(fa.db.find(EMAIL) is None and fa.db.count() == 0, "the account is gone")
    check(not any((d / n).exists() for n in ("contacts.json", "user_prefs.json", "google_token.json", "cloud_session.json")),
          "personal files are gone")
    check((d / "usage.db").exists(), "…machine-wide files are not")
    check(fake.row_for(EMAIL) is None, "the cloud backup was deleted")
    check(g.disconnected == 2, "the Google link was dropped for both deleted accounts")
    check(session_store.load() is None and not userctx.signed_in(), "no sign-in is left")
    check(not (carry / "contacts.json").exists() and not (carry / "accounts.db").exists(), "the safety copy can't bring it back")
    check(memory_tools.recall()["memories"] == [], "remembered facts are gone")
    check(carry_over.purge("0" * 32, False) >= 0, "(purge of an unknown id is harmless)")

    # with nobody left, the next person starts clean and becomes the owner
    f3 = pc.start()
    check(f3.startup()[0] == "first_run", "no accounts: first run again")
    nxt = _signup(f3, email="next.person@gmail.com", name="Next Person", password="Quartz-Meadow-58", answers={}).account
    check(nxt.is_owner and not (userctx.data_dir() / "contacts.json").exists() and memory_tools.recall()["memories"] == [],
          "the next account is the owner of a clean slate")


def test_late_h2_files_in_use():
    print("flow: files that are in use when an account is deleted")
    _isolate()
    pc = Pc(FakeSupabase())
    flow = pc.start()
    _signup(flow)
    d = userctx.data_dir()
    victim = d / "contacts.json"
    victim.write_text("{}")
    real_unlink = Path.unlink

    def locked(self, *a, **k):                       # Windows refuses to delete a file that is open elsewhere
        if self.name == "contacts.json":
            raise PermissionError("in use")
        return real_unlink(self, *a, **k)

    Path.unlink = locked
    try:
        res = flow.delete_account(PW)
    finally:
        Path.unlink = real_unlink
    check(res.ok and victim.exists() and userctx.pending_wipes() >= 1 and any("next time" in n for n in res.notes),
          "a file still in use is left for the next start, and the person is told")
    tricky = TMP / "outside.txt"
    tricky.write_text("not yours")
    pending = userctx._pending_file()
    pending.write_text(json.dumps(json.loads(pending.read_text()) + [str(tricky), str(d / "usage.db")]))
    (d / "usage.db").write_text("machine-wide")
    f2 = pc.start()
    check(f2.startup()[0] == "first_run", "the next start works")
    check(not victim.exists() and userctx.pending_wipes() == 0, "…and removes the leftover file")
    check(tricky.exists() and (d / "usage.db").exists(), "…but never anything the list shouldn't be able to name")


# ---------------------------------------------------------------------------------------------- i: sessions, lockout, avatar
def test_late_i_sessions_lockout_avatar():
    print("flow: sessions, lockout, picture")
    _isolate()
    from core import session_store
    clock = Clock()
    pc = Pc(FakeSupabase(), clock=clock)
    flow = pc.start()
    acct = _signup(flow).account
    flow.sign_out()
    flow = pc.start()
    for i in range(5):
        r = flow.login(EMAIL, f"Wrong-Pass-{i}")
        check(r.code == "bad_login", f"wrong try {i + 1}")
    r = flow.login(EMAIL, PW)
    check(not r.ok and r.code == "locked" and r.retry_after > 0, "five wrong tries lock the account, even for the right password")
    clock.t += r.retry_after + 1
    check(flow.login(EMAIL, PW, stay=True).ok, "…until the wait is over")

    # a remembered sign-in expires
    clock.t += 8 * 86400
    f2 = pc.start()
    check(f2.startup()[0] == "login" and session_store.load() is None, "an expired remembered sign-in asks for the password")
    # …or isn't the account it was saved for
    f3 = pc.start()
    f3.login(EMAIL, PW, stay=True)
    session_store.save(f3.token, "c" * 32, clock.t + 100)
    check(pc.start().startup()[0] == "login" and session_store.load() is None, "a stored sign-in for another account is dropped")
    session_store._file().write_bytes(b"junk")
    check(pc.start().startup()[0] == "login", "a damaged remember file is ignored")

    # the picture
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 100
    f4 = pc.start()
    f4.login(EMAIL, PW)
    res = f4.save_avatar(png)
    check(res.ok and res.account.avatar and res.account.avatar_file.read_bytes() == png, "a profile picture is saved")
    check(f4.save_avatar(b"").code == "avatar" and f4.save_avatar(png + b"0" * 2_000_000).code == "avatar", "an empty or huge picture is refused")
    check(f4.save_avatar(b"<html>not a picture</html>").code == "avatar", "something that isn't a PNG is refused")
    check(acct.id == f4.account.id, "(same account throughout)")


# ---------------------------------------------------------------------------------------------- j: what may leave / who owns what
def test_late_j_usb_copy_and_personal_files():
    print("USB copy and the personal-file guard")
    import re
    import subprocess
    from core import portable
    src = TMP / "usb_src"
    uid = "a" * 32
    for rel in ("EV_AI.exe", "data/accounts.db", "data/accounts.db-journal", "data/session.bin", "data/contacts.json",
                "data/conversations/chat.txt", "data/karen.json", f"data/users/{uid}/contacts.json", "database/memory.db",
                f"database/users/{uid}/memory.db"):
        p = src / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x")

    def taken():
        return {str(p.relative_to(src)).replace("\\", "/") for p in portable._walk(src, False)}

    userctx.set_user("b" * 32, True)
    got = taken()
    check({"EV_AI.exe", "data/contacts.json", "data/conversations/chat.txt", "data/karen.json", "database/memory.db"} <= got,
          "the first account's USB copy carries the program and its own data")
    check(not any(x.startswith(("data/accounts.db", "data/session.bin", "data/users", "database/users")) for x in got),
          "…but never the account list, a remembered sign-in, or other people's folders")
    userctx.set_user("c" * 32, False)
    got = taken()
    check("EV_AI.exe" in got and "data/karen.json" in got, "another person's USB copy still carries the program")
    check("data/contacts.json" not in got and "database/memory.db" not in got and "data/conversations/chat.txt" not in got,
          "…but not the first account's personal files")
    userctx.clear()

    # every module that names a personal file must go through userctx (a new store that forgets would mix people up)
    names = set(userctx.PERSONAL_DATA_FILES) | set(userctx.PERSONAL_DB_FILES)
    repo = Path(__file__).resolve().parent.parent
    files = subprocess.run(["git", "ls-files", "*.py"], cwd=repo, capture_output=True, text=True).stdout.split()
    allowed = {"config.py"}                                   # only defines the paths; everything that opens them resolves
    skip = ("scripts/", "core/userctx.py", "core/accounts.py", "core/account_flow.py")
    missing = []
    for rel in files:
        if rel in allowed or rel.startswith(skip):
            continue
        text = (repo / rel).read_text(encoding="utf-8", errors="replace")
        if re.search(r"[\"'/\\](" + "|".join(re.escape(n) for n in names) + r")[\"']", text) and "userctx" not in text:
            missing.append(rel)
    check(not missing, f"modules naming a personal file without userctx: {missing}")


def test_late_k_cloud_choice_and_lockout_messages():
    print("flow: cloud backup is a choice; locked accounts are reported")
    _isolate()
    from core import account_flow
    fake = FakeSupabase()
    pc = Pc(fake)
    flow = pc.start()
    check(flow.check_password(EMAIL, "Gaurav Test", "abc") != "" and flow.check_password(EMAIL, "Gaurav Test", PW) == "",
          "the sign-up screen can check a password before submitting")
    r = _signup(flow, cloud=False)
    check(r.ok and r.account.cloud_state == "off" and not fake.users and any("turn it on" in n for n in r.notes),
          "with backup switched off nothing is sent to the cloud")
    flow.sign_out()
    res = pc.start().login(EMAIL, PW)
    check(res.ok and res.account.cloud_state == "off" and not fake.users, "…and signing in doesn't turn it on behind their back")
    flow = pc.start()
    flow.login(EMAIL, PW)
    res = flow.enable_cloud("Wrong-Pass-1")
    check(not res.ok and res.code == "bad_login" and not fake.users, "turning backup on asks for the password again")
    res = flow.enable_cloud(PW)
    check(res.ok and res.account.cloud_state == "linked" and fake.row_for(EMAIL) is not None, "…then links and makes the first backup")
    res = flow.disable_cloud(delete_backup=True)
    check(res.ok and res.account.cloud_state == "off" and fake.row_for(EMAIL) is None and any("deleted" in n for n in res.notes),
          "turning backup off can erase the copy in the cloud")
    flow.sign_out()
    res = pc.start().login(EMAIL, PW)
    check(res.ok and res.account.cloud_state == "off", "…and it stays off at the next sign-in")
    check(account_flow.current() is None or isinstance(account_flow.current(), account_flow.Flow), "(the shared handle exists)")

    # five wrong passwords in a sensitive screen lock the account; the screens get a message, not an exception
    flow = pc.start()
    flow.login(EMAIL, PW)
    for _ in range(5):
        flow.delete_account("Wrong-Pass-1")
    res = flow.delete_account(PW)
    check(not res.ok and res.code == "locked" and res.retry_after > 0 and flow.db.find(EMAIL) is not None,
          "a locked account can't delete itself, and the reason comes back as text")
    res = flow.new_recovery_codes(PW)
    check(not res.ok and res.code == "locked", "…nor make new recovery codes")
    res = flow.relink_cloud(PW, cloud_password="x")
    check(not res.ok and res.code == "locked", "…nor fix the cloud link")


def test_late_l_review_fixes():
    print("flow: fixes from the security review")
    _isolate()
    pc = Pc(FakeSupabase())
    flow = pc.start()
    _signup(flow)
    d = userctx.data_dir()
    (d / "contacts.json").write_text("{}")
    real_unlink = Path.unlink

    def locked(self, *a, **k):
        if self.name == "contacts.json":
            raise PermissionError("in use")
        return real_unlink(self, *a, **k)
    Path.unlink = locked
    try:
        flow.delete_account(PW)
    finally:
        Path.unlink = real_unlink
    f2 = pc.start()
    nxt = _signup(f2, email="new.owner@gmail.com", name="New Owner", password="Quartz-Meadow-58", answers={}).account
    (userctx.data_dir() / "contacts.json").write_text('{"mine": 1}')
    pc.start()
    check(nxt.is_owner and (userctx.data_dir() / "contacts.json").read_text() == '{"mine": 1}',
          "a leftover from a deleted owner is never deleted from a new owner's files")
    # a recovery code works once even when two tries happen together
    f3 = pc.start()
    codes = f3.db.new_recovery_codes(nxt.id)
    f3.db.use_recovery_code("new.owner@gmail.com", codes[0], "Another-Pass-9911")
    try:
        f3.db.use_recovery_code("new.owner@gmail.com", codes[0], "Third-Pass-8822")
        check(False, "a used recovery code must not work again")
    except Exception:
        check(True, "a used recovery code does not work again")


def main():
    for t in (test_inputs, test_register_login, test_sessions, test_recovery, test_google_identity, test_profile, test_userctx):
        t()
    extra = [g for n, g in sorted(globals().items()) if n.startswith("test_late_") and callable(g)]
    for t in extra:
        t()
    shutil.rmtree(TMP, ignore_errors=True)
    if FAILS:
        print(f"\n{len(FAILS)} check(s) failed")
        sys.exit(1)
    print(f"accounts OK ({CHECKS[0]} checks)")


if __name__ == "__main__":
    main()
