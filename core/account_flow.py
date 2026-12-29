"""
core/account_flow.py
--------------------
What happens when someone signs up, signs in, signs out, forgets a password or deletes their account.

core/accounts.py keeps the local account database; this module adds the rest around it:
  * the Supabase link (the same Gmail and password make a cloud account, so the settings, facts and profile can be
    backed up encrypted and restored on another PC) and "Continue with Google"
  * choosing who is signed in for the rest of the app (core/userctx.py), applying the setup answers, and the
    "stay signed in" token (core/session_store.py)
  * recovery, password change, data export and complete deletion

Everything here blocks (hashing, the network), so the screens call it from a worker thread. Methods return a
Result with plain-language text instead of raising. The Supabase calls are best effort: no internet never stops
someone using EV; the cloud link just waits ("pending") and is tried again at the next sign-in.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

from core import accounts as _acc
from core import personalise, session_store, userctx
from core import profile_options as po
from core.accounts import Account, AccountError

CONSENT_VERSION = 1
_SECRET_WORDS = ("key", "token", "secret", "password", "device_id")


@dataclass
class Result:
    ok: bool = False
    code: str = ""
    message: str = ""
    account: Account | None = None
    notes: list = field(default_factory=list)
    recovery_codes: list = field(default_factory=list)
    identity: dict = field(default_factory=dict)
    retry_after: int = 0
    needs_setup: bool = False


def _fail(e: AccountError) -> Result:
    return Result(False, e.code, e.message, retry_after=e.retry_after)


_current: "Flow | None" = None


def current() -> "Flow | None":
    """The Flow of this run (the sign-in gate sets it). None when EV was started without signing in (guest mode)."""
    return _current


def set_current(flow: "Flow | None") -> None:
    global _current
    _current = flow


class Flow:
    def __init__(self, db: _acc.Accounts | None = None, cloud_factory=None, google=None):
        self.db = db or _acc.get()
        self._cloud_factory = cloud_factory or self._default_cloud
        self._google = google
        self.account: Account | None = None
        self.token = ""
        self.remembered = False                    # True when this sign-in is kept on the PC for the next start

    def _reauth(self, acct: Account, password: str) -> "Result | None":
        """None when the password is right (asked again before anything sensitive); otherwise the Result that says
        why not: wrong, or the account is locked for a while after too many wrong tries."""
        try:
            if self.db.verify_password(acct.id, password):
                return None
        except AccountError as e:
            return _fail(e)
        return Result(False, "bad_login", "That password isn't right.")

    # ------------------------------------------------------------------ plumbing
    @staticmethod
    def _default_cloud(path: Path):
        from core import cloud
        return cloud.Cloud(session_path=path)

    def cloud_for(self, acct: Account):
        return self._cloud_factory(acct.data_dir / "cloud_session.json")

    def _g(self):
        if self._google is None:
            from core import google_account
            self._google = google_account
        return self._google

    @staticmethod
    def _drop(path: Path) -> None:
        try:
            path.unlink()
        except OSError:
            pass

    @staticmethod
    def _days(acct: Account, stay: bool | None) -> int:
        if stay is False:
            return 0
        setting = int(acct.stay_signed_in or 0)
        return (setting or 7) if stay is True else setting

    def begin_session(self, acct: Account, *, stay: bool | None = None, token: str = "") -> Account:
        """Makes `acct` the signed-in person for the whole app (their folders, settings and EV's manner of speaking)."""
        userctx.set_user(acct.id, acct.is_owner)
        personalise.set_current(acct)
        try:
            from core import cloud
            cloud.reset()                               # the next cloud.get() reads this person's session
        except Exception:                               # noqa: BLE001
            pass
        self.account = acct
        if token:
            self.token = token                          # a remembered sign-in keeps its token
            self.remembered = True
            return acct
        days = self._days(acct, stay)
        self.token = self.db.create_session(acct.id, days)
        self.remembered = False
        if days > 0:                                    # False when the PC can't protect the token: then it isn't kept
            self.remembered = session_store.save(self.token, acct.id, self.db.session_expiry(self.token))
        else:
            session_store.clear()
        return acct

    # ------------------------------------------------------------------ starting EV
    def startup(self) -> tuple[str, Account | None]:
        """What to show first: 'first_run' (no accounts yet), 'resume' (a remembered sign-in is still valid, already
        signed in) or 'login'."""
        try:
            userctx.finish_pending_wipes(bool(self.db.get_meta("owner_id")))  # files an earlier deletion couldn't remove while they were open
        except Exception:                                # noqa: BLE001
            pass
        if not self.db.has_users():
            return "first_run", None
        saved = session_store.load()
        if saved:
            token, uid, _exp = saved
            acct = self.db.resume(token)
            if acct is not None and acct.id == uid:
                self.begin_session(acct, token=token)
                return "resume", acct
            session_store.clear()
        return "login", None

    def last_email(self) -> str:
        return self.db.last_email()

    def check_email(self, email: str) -> str:
        """'' when this Gmail can be used for a new account, otherwise the sentence to show."""
        try:
            addr = _acc.clean_email(email)
        except AccountError as e:
            return e.message
        if self.db.find(addr) is not None:
            return "An EV account for this Gmail already exists on this PC. Sign in instead."
        return ""

    def default_answers(self) -> dict:
        """Starting choices for the setup screens. The first account on this PC starts from the settings already
        there; later accounts start from EV's own defaults, not from someone else's settings."""
        if self.db.has_users():
            from core import user_prefs
            return _answers_from_defaults(user_prefs.DEFAULTS)
        return personalise.default_answers()

    # ------------------------------------------------------------------ signing up
    def register(self, *, email: str, full_name: str, password: str | None, answers: dict, consent: dict,
                 identity: dict | None = None, stay: str = "7", cloud: bool = True) -> Result:
        consent = dict(consent or {})
        if not (consent.get("terms") and consent.get("privacy")):
            return Result(False, "consent", "Please accept the Terms and the Privacy Policy to continue.")
        consent.update({"at": time.time(), "version": CONSENT_VERSION})
        ident = identity or {}
        try:
            acct = self.db.register(email=email, full_name=full_name, password=password or None,
                                    google_sub=str(ident.get("sub") or ""), email_verified=bool(ident.get("email_verified")),
                                    profile=po.clean_profile(answers or {}), consent=consent, stay_signed_in=stay)
        except AccountError as e:
            return _fail(e)
        notes: list = []
        self.begin_session(acct)                                   # their folders first, then their settings
        try:
            personalise.apply_answers(answers or {})
        except Exception as e:                                     # noqa: BLE001
            notes.append(f"Some settings couldn't be applied ({e}).")
        ok, msg = personalise.apply_windows_startup(answers or {})
        if not ok and msg:
            notes.append(msg)
        acct = self.db.update(acct.id, onboarded=True)
        codes = self.db.new_recovery_codes(acct.id) if acct.has_password else []
        if password and not cloud:
            notes.append("Cloud backup is off. You can turn it on in Settings > Your EV account.")
        elif password:
            acct, note = self._set_cloud(acct, *self.link_cloud(acct, password))
            if note:
                notes.append(note)
            if acct.cloud_state == "linked":
                self._first_sync(acct, answers)                    # a first backup, so a new PC can restore this account
        else:
            notes.append("Cloud backup is off until you add a password (Settings > Your EV account).")
        self.account = acct
        personalise.set_current(acct)
        return Result(True, account=acct, notes=notes, recovery_codes=codes)

    def complete_setup(self, answers: dict, consent: dict) -> Result:
        """For an account that exists but has not been through the setup screens (restored from the cloud)."""
        acct = self.account
        if acct is None:
            return Result(False, "signed_out", "Please sign in first.")
        consent = {**(consent or {}), "at": time.time(), "version": CONSENT_VERSION}
        try:
            acct = self.db.update(acct.id, profile=po.clean_profile(answers or {}), consent=consent, onboarded=True)
        except AccountError as e:
            return _fail(e)
        personalise.apply_answers(answers or {})
        personalise.apply_windows_startup(answers or {})
        self.account = acct
        personalise.set_current(acct)
        return Result(True, account=acct)

    # ------------------------------------------------------------------ signing in
    def login(self, email: str, password: str, stay: bool | None = None) -> Result:
        try:
            acct = self.db.login(email, password)
        except AccountError as e:
            if e.code == "bad_login" and self.db.find(email) is None:
                restored = self.restore_from_cloud(email, password, stay)
                if restored is not None:
                    return restored
                return Result(False, "no_account", "There's no EV account for that Gmail on this PC. "
                                                   "Check the address, or create a new account.")
            return _fail(e)
        self.begin_session(acct, stay=stay)
        notes = []
        try:
            acct, note = self._on_login_cloud(acct, password)
            if note:
                notes.append(note)
        except Exception:                                          # noqa: BLE001 - the cloud never blocks a sign-in
            pass
        self.account = acct
        return Result(True, account=acct, notes=notes, needs_setup=not acct.onboarded)

    def google_identity(self, timeout: float = 180.0, open_browser=None) -> Result:
        """Opens Google's account chooser (blocks until the person finishes)."""
        g = self._g()
        ok, msg, ident = g.sign_in_identity(timeout) if open_browser is None else g.sign_in_identity(timeout, open_browser)
        return Result(ok, "" if ok else "google", "" if ok else msg, identity=ident)

    def login_google(self, identity: dict, stay: bool | None = None) -> Result:
        try:
            acct = self.db.login_google(identity)
        except AccountError as e:
            return _fail(e)
        if acct is None:
            return Result(False, "no_account", "There's no EV account for this Gmail yet. Let's make one.", identity=identity)
        self.begin_session(acct, stay=stay)
        return Result(True, account=acct, needs_setup=not acct.onboarded)

    def sign_out(self) -> None:
        acct = self.account
        if acct is not None:
            try:
                self.db.log_out(acct.id, self.token)
            except Exception:                                      # noqa: BLE001
                pass
        session_store.clear()
        try:
            from core import cloud
            cloud.reset()
        except Exception:                                          # noqa: BLE001
            pass
        personalise.clear_current()
        userctx.clear()
        self.account, self.token, self.remembered = None, "", False

    def on_exit(self) -> None:
        """Called when EV closes: a sign-in that wasn't meant to be remembered ends here."""
        if self.account is not None and self.token and not self.remembered:
            try:
                self.db.end_session(self.token)
                session_store.clear()
            except Exception:                                      # noqa: BLE001
                pass

    # ------------------------------------------------------------------ the cloud link
    def _set_cloud(self, acct: Account, state: str, note: str) -> tuple[Account, str]:
        if state != acct.cloud_state:
            acct = self.db.update(acct.id, cloud_state=state)
        return acct, note

    def link_cloud(self, acct: Account, password: str) -> tuple[str, str]:
        """Connects this account to Supabase with the same Gmail and password. Returns (state, a note or '')."""
        cloud = self.cloud_for(acct)
        kind, _msg = cloud.sign_in_kind(acct.email, password)
        if kind == "ok":
            return "linked", ""
        if kind == "unconfirmed":
            return "pending", "Cloud backup is waiting for you to confirm your email. Open the message sent to your Gmail."
        if kind == "offline":
            return ("pending" if acct.cloud_state == "off" else acct.cloud_state), \
                   "You're offline, so cloud backup will connect the next time you sign in."
        ok, msg2 = cloud.sign_up(acct.email, password, acct.full_name)
        if ok and cloud.signed_in:
            return "linked", ""
        if ok:
            return "pending", "We sent a confirmation email to your Gmail. Confirm it to turn on cloud backup."
        if "already" in msg2.lower():
            return "relink", ("Your Gmail already has a cloud account with a different password, so cloud backup is off. "
                              "Fix it in Settings > Your EV account.")
        return acct.cloud_state, msg2

    def _on_login_cloud(self, acct: Account, password: str) -> tuple[Account, str]:
        if acct.cloud_state == "off":                               # never linked, or turned off by the person
            return acct, ""
        cloud = self.cloud_for(acct)
        if acct.cloud_state == "linked" and cloud.signed_in:
            return acct, ""
        if acct.cloud_state == "relink" and cloud.signed_in:        # the EV password changed while the cloud was out of reach
            ok, _msg = self._rekey_cloud(cloud, password)
            if ok:
                acct, _ = self._set_cloud(acct, "linked", "")
                return acct, ""
        before = acct.cloud_state
        state, note = self.link_cloud(acct, password)
        acct, note = self._set_cloud(acct, state, note)
        if state == "linked" and before != "linked":
            self._first_sync(acct, None, local_wins=True)          # the link just completed: make the first backup
        return acct, ("" if state == "linked" else note)

    def _first_sync(self, acct: Account, answers: dict | None, local_wins: bool = False) -> None:
        """The first backup after the cloud link is made. If this Gmail already had a backup (from another PC), its facts
        and chat summary are merged in, but the choices just made on the setup screens (or, with local_wins, every
        setting on this PC) win over the backed-up settings."""
        try:
            from core import cloud as _cloud
            cloud = self.cloud_for(acct)
            ok, remote, _m = cloud.pull()
            if not ok:
                return
            if remote:
                keep = set(personalise.prefs_from_answers(answers or {}))
                if personalise.interest_sizes(po.clean_profile(answers or {}).get("interests")):
                    keep.add("home_sizes")
                remote = {**remote, "prefs": {k: v for k, v in (remote.get("prefs") or {}).items()
                                              if not local_wins and k not in keep}}
                _cloud.apply(remote)
            cloud.push(_cloud.collect())
        except Exception:                                          # noqa: BLE001 - the cloud never blocks anything
            pass

    @staticmethod
    def _rekey_cloud(cloud, new_password: str) -> tuple[bool, str]:
        """Changes the cloud password without losing the backup: the old copy is read with the old key first and merged
        into this PC, then the merged copy is uploaded under the new key. (Returns ok, and a sentence when it failed.)"""
        from core import cloud as _cloud
        try:
            ok, remote, msg = cloud.pull()
        except Exception as e:                                     # noqa: BLE001
            ok, remote, msg = False, None, str(e)
        if not ok:                                                 # never overwrite a backup that couldn't be read first
            return False, "The existing cloud backup couldn't be read, so nothing was changed. " + (msg or "Try again online.")
        if remote:
            _cloud.apply(remote)
        ok, msg = cloud.change_password(new_password)
        if not ok:
            return False, msg
        pushed, why = cloud.push(_cloud.collect())
        if not pushed:                                             # the backup is still under the old key: say so, relink later
            return False, "The cloud password changed but the backup couldn't be uploaded yet (" + (why or "offline") + ")."
        return True, ""

    def check_password(self, email: str, full_name: str, password: str) -> str:
        """The plain-language problem with a password someone is about to choose ('' when it is fine)."""
        from core import passwords
        return passwords.check_policy(password or "", (email or "").strip().lower(), full_name or "") or ""

    def enable_cloud(self, password: str) -> Result:
        """Turns encrypted cloud backup on for an account that has it off. The password makes the key, so it is asked again."""
        acct = self.account
        if acct is None:
            return Result(False, "signed_out", "Please sign in first.")
        if not acct.has_password:
            return Result(False, "no_password", "Add a password first: the backup is locked with it.")
        bad = self._reauth(acct, password)
        if bad is not None:
            return bad
        acct, note = self._set_cloud(acct, *self.link_cloud(acct, password))
        if acct.cloud_state == "linked":
            self._first_sync(acct, None, local_wins=True)
        self.account = acct
        return Result(True, account=acct, notes=[note] if note else [])

    def disable_cloud(self, delete_backup: bool = False) -> Result:
        """Turns cloud backup off on this PC. With delete_backup the copy held in the cloud is erased as well."""
        acct = self.account
        if acct is None:
            return Result(False, "signed_out", "Please sign in first.")
        notes = []
        cloud = self.cloud_for(acct)
        if delete_backup and cloud.signed_in:
            ok, msg = cloud.delete_data()
            notes.append("Your cloud backup was deleted." if ok else "The cloud backup couldn't be deleted: " + msg)
        try:
            cloud.sign_out()
        except Exception:                                          # noqa: BLE001
            pass
        try:
            from core import cloud as _cloud
            _cloud.reset()
        except Exception:                                          # noqa: BLE001
            pass
        self.account, _ = self._set_cloud(acct, "off", "")
        return Result(True, account=self.account, notes=notes)

    def sync_now(self) -> tuple[bool, str]:
        """Backs up to / restores from the cloud for whoever is signed in. Run it off the screen thread."""
        acct = self.account
        if acct is None or acct.cloud_state != "linked":
            return False, "Cloud backup isn't turned on."
        try:
            return self.cloud_for(acct).sync()
        except Exception as e:                                     # noqa: BLE001
            return False, f"Sync failed: {e}"

    def relink_cloud(self, local_password: str, cloud_password: str = "", emailed_code: str = "") -> Result:
        """Settings > Your EV account > Fix cloud backup: the cloud account has a different password. Either type the old
        cloud password, or use a code emailed by Supabase. Either way the cloud password becomes the EV one."""
        acct = self.account
        if acct is None:
            return Result(False, "signed_out", "Please sign in first.")
        bad = self._reauth(acct, local_password)
        if bad is not None:
            return bad
        cloud = self.cloud_for(acct)
        if emailed_code:
            # the old backup was locked with a password nobody remembers, so it can't be read: a new one replaces it
            ok, msg = cloud.reset_password_with_code(acct.email, emailed_code, local_password)
            if ok:
                try:
                    from core import cloud as _cloud
                    cloud.push(_cloud.collect())
                except Exception:                                  # noqa: BLE001
                    pass
        else:
            kind, msg = cloud.sign_in_kind(acct.email, cloud_password)
            ok = kind == "ok"
            if ok:
                ok, msg = self._rekey_cloud(cloud, local_password)          # keeps what the old backup holds
            else:
                msg = "That isn't the password of your cloud account." if kind == "bad_credentials" else msg
        if not ok:
            return Result(False, "cloud", msg)
        self.account, _ = self._set_cloud(acct, "linked", "")
        return Result(True, account=self.account)

    def send_cloud_code(self) -> tuple[bool, str]:
        acct = self.account
        if acct is None:
            return False, "Please sign in first."
        return self.cloud_for(acct).send_code(acct.email)

    def restore_from_cloud(self, email: str, password: str, stay: bool | None = None) -> Result | None:
        """No account for this Gmail on this PC. If Supabase knows it (made on another PC), rebuild it here and
        bring the settings back. None when the cloud doesn't know it either."""
        try:
            addr = _acc.clean_email(email)
        except AccountError:
            return None
        tmp = userctx.state_dir() / "pending_cloud_session.json"
        cloud = self._cloud_factory(tmp)
        kind, _msg = cloud.sign_in_kind(addr, password)
        if kind != "ok":
            self._drop(tmp)
            return None
        ok, remote, _m = cloud.pull()
        part = (remote or {}).get("account") if ok and isinstance(remote, dict) else None
        part = part if isinstance(part, dict) else {}
        raw_name = part.get("name") or cloud.user_name or addr.split("@")[0].replace(".", " ").title()
        try:
            name = _acc.clean_name(raw_name)
        except AccountError:
            name = "EV User"
        try:
            acct = self.db.register(email=addr, full_name=name, password=password, profile=part.get("profile") or {},
                                    consent=part.get("consent") or {}, stay_signed_in="7")
        except AccountError as e:
            self._drop(tmp)
            if e.code == "password":
                return Result(False, "weak_cloud", "We found your cloud backup, but its password doesn't meet EV's password "
                                                   "rules (" + e.message.rstrip(".") + "). Create a new EV account with a stronger "
                                                   "password, then reconnect the backup in Settings.")
            return _fail(e)
        self._drop(tmp)
        self.begin_session(acct, stay=stay)
        notes = ["Welcome back. Your EV account was restored from your cloud backup."]
        acct, _ = self._set_cloud(acct, *self.link_cloud(acct, password))
        if part:
            acct = self.db.update(acct.id, onboarded=True)
            try:
                self.cloud_for(acct).sync()
            except Exception:                                      # noqa: BLE001
                pass
        self.account = acct
        personalise.set_current(acct)
        return Result(True, account=acct, notes=notes, needs_setup=not acct.onboarded)

    # ------------------------------------------------------------------ forgot password
    def _after_reset(self, acct: Account, new_password: str, via: str, cloud_done: bool = False) -> Result:
        session_store.clear()
        self.begin_session(acct, stay=None)
        notes = [f"Your password was reset ({via})."]
        try:
            cloud = self.cloud_for(acct)
            if cloud_done and cloud.signed_in:                     # the emailed-code reset already set the cloud password
                acct, _ = self._set_cloud(acct, "linked", "")
                from core import cloud as _cloud
                cloud.push(_cloud.collect())                       # the old backup can't be read with the new key
            elif cloud.signed_in and acct.cloud_state == "linked":
                ok, msg = self._rekey_cloud(cloud, new_password)   # this PC still has the cloud key: update it too
                if not ok:
                    acct, _ = self._set_cloud(acct, "relink", "")
                    notes.append("Your cloud password couldn't be updated: " + msg)
            else:
                acct, note = self._on_login_cloud(acct, new_password)
                if note:
                    notes.append(note)
        except Exception:                                          # noqa: BLE001
            pass
        self.account = acct
        return Result(True, account=acct, notes=notes, needs_setup=not acct.onboarded)

    def recover_with_code(self, email: str, code: str, new_password: str) -> Result:
        try:
            acct = self.db.use_recovery_code(email, code, new_password)
        except AccountError as e:
            return _fail(e)
        res = self._after_reset(acct, new_password, "recovery code")
        left = self.db.recovery_codes_left(acct.id)
        res.notes.append(f"{left} recovery code{'s' if left != 1 else ''} left." if left else
                         "You've used all your recovery codes. Make new ones in Settings.")
        return res

    def recover_with_google(self, identity: dict, new_password: str) -> Result:
        try:
            acct = self.db.reset_with_identity(identity, new_password)
        except AccountError as e:
            return _fail(e)
        return self._after_reset(acct, new_password, "confirmed with Google")

    def send_email_code(self, email: str) -> tuple[bool, str]:
        """Emails a one-time code (through Supabase) to a Gmail that has an account on this PC."""
        generic = "If that Gmail has an EV account, a code is on its way."
        acct = self.db.find(email)
        if acct is None:
            return True, generic
        ok, msg = self.cloud_for(acct).send_code(acct.email)
        return (True, generic) if ok else (False, msg)

    def recover_with_email_code(self, email: str, code: str, new_password: str) -> Result:
        acct = self.db.find(email)
        if acct is None:
            return Result(False, "bad_code", "That code didn't work or has expired.")
        err = _policy_error(new_password, acct)
        if err:
            return Result(False, "password", err)
        cloud = self.cloud_for(acct)
        ok, msg = cloud.reset_password_with_code(acct.email, code, new_password)
        if not ok:
            return Result(False, "bad_code", msg)
        try:
            acct = self.db.reset_verified_email(acct.email, new_password)
        except AccountError as e:
            return _fail(e)
        return self._after_reset(acct, new_password, "confirmed by email", cloud_done=True)

    # ------------------------------------------------------------------ the account itself
    def change_password(self, old: str, new: str) -> Result:
        acct = self.account
        if acct is None:
            return Result(False, "signed_out", "Please sign in first.")
        try:
            acct = self.db.change_password(acct.id, old, new, keep_token=self.token)
        except AccountError as e:
            return _fail(e)
        notes = []
        if acct.cloud_state == "linked":
            ok, msg = self._rekey_cloud(self.cloud_for(acct), new)
            if not ok:
                acct, _ = self._set_cloud(acct, "relink", "")
                notes.append("Your EV password changed but the cloud password didn't: " + msg)
        self.account = acct
        return Result(True, account=acct, notes=notes)

    def add_password(self, new: str) -> Result:
        """For an account that signs in with Google only: add a password (this also turns on cloud backup)."""
        acct = self.account
        if acct is None:
            return Result(False, "signed_out", "Please sign in first.")
        try:
            acct = self.db.set_password(acct.id, new, keep_token=self.token)
        except AccountError as e:
            return _fail(e)
        acct, note = self._set_cloud(acct, *self.link_cloud(acct, new))
        if acct.cloud_state == "linked":
            self._first_sync(acct, None, local_wins=True)          # the cloud link is new: make the first backup
        self.account = acct
        codes = self.db.new_recovery_codes(acct.id)
        return Result(True, account=acct, notes=[note] if note else [], recovery_codes=codes)

    def new_recovery_codes(self, password: str) -> Result:
        acct = self.account
        if acct is None:
            return Result(False, "signed_out", "Please sign in first.")
        if acct.has_password:
            bad = self._reauth(acct, password)
            if bad is not None:
                return bad
        return Result(True, account=acct, recovery_codes=self.db.new_recovery_codes(acct.id))

    def save_profile(self, *, full_name: str | None = None, profile: dict | None = None, consent: dict | None = None,
                     stay: str | None = None) -> Result:
        acct = self.account
        if acct is None:
            return Result(False, "signed_out", "Please sign in first.")
        old_lang = acct.profile.get("language", "en")
        try:
            acct = self.db.update(acct.id, full_name=full_name, profile=profile, consent=consent, stay_signed_in=stay)
        except AccountError as e:
            return _fail(e)
        lang = acct.profile.get("language", "en")
        if lang != old_lang:
            from core import user_prefs
            user_prefs.set_value("language", lang)
            current = str(user_prefs.get("ev_voice") or "")
            if current not in {v for v, _l in personalise.voices_for(lang)}:
                user_prefs.set_value("ev_voice", personalise.default_voice(lang))
        if stay is not None:
            days = int(acct.stay_signed_in or 0)
            if days <= 0:
                session_store.clear()
                self.remembered = False
            elif self.token:                                       # a fresh token that lasts as long as the new choice
                self.db.end_session(self.token)
                self.token = self.db.create_session(acct.id, days)
                self.remembered = session_store.save(self.token, acct.id, self.db.session_expiry(self.token))
        self.account = acct
        personalise.set_current(acct)
        return Result(True, account=acct)

    def save_avatar(self, png_bytes: bytes) -> Result:
        acct = self.account
        if acct is None:
            return Result(False, "signed_out", "Please sign in first.")
        if not png_bytes or len(png_bytes) > 2_000_000:
            return Result(False, "avatar", "That picture is too big. Pick a smaller one.")
        if not png_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
            return Result(False, "avatar", "That doesn't look like a picture EV can use. Pick a PNG or JPG image.")
        try:
            acct.avatar_file.parent.mkdir(parents=True, exist_ok=True)
            acct.avatar_file.write_bytes(png_bytes)
            acct = self.db.update(acct.id, avatar=True)
        except OSError as e:
            return Result(False, "avatar", f"The picture couldn't be saved ({e}).")
        self.account = acct
        return Result(True, account=acct)

    # ------------------------------------------------------------------ privacy: export and delete
    def export_data(self, dest: Path) -> Result:
        """Writes everything EV holds about this person to a readable JSON file."""
        acct = self.account
        if acct is None:
            return Result(False, "signed_out", "Please sign in first.")
        from core import user_prefs
        settings = {k: v for k, v in user_prefs.load().items() if not any(w in k.lower() for w in _SECRET_WORDS)}
        data: dict = {}
        skip = {"google_token.json", "cloud_session.json", "user_prefs.json", "user_prefs.bak.json", "user_prefs.corrupt.json"}
        for name in userctx.PERSONAL_DATA_FILES:
            f = acct.data_dir / name
            if name.endswith(".json") and name not in skip and f.is_file():
                try:
                    data[name] = json.loads(f.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    pass
        try:
            from core.memory import MemoryStore
            data["memories"] = MemoryStore().recall()["memories"]
        except Exception:                                          # noqa: BLE001
            pass
        out = {"exported_at": time.strftime("%Y-%m-%d %H:%M:%S"), "account": self.db.export(acct.id),
               "settings": settings, "data": data}
        try:
            dest = Path(dest)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(json.dumps(out, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
        except OSError as e:
            return Result(False, "export", f"The file couldn't be written ({e}).")
        return Result(True, account=acct, message=str(dest))

    def delete_account(self, password: str = "", typed_email: str = "") -> Result:
        """Deletes the account, its cloud backup, its Google link and every personal file. Cannot be undone."""
        acct = self.account
        if acct is None:
            return Result(False, "signed_out", "Please sign in first.")
        if acct.has_password:
            bad = self._reauth(acct, password)
            if bad is not None:
                bad.message = bad.message if bad.code == "locked" else "That password isn't right, so nothing was deleted."
                return bad
        elif (typed_email or "").strip().lower() != acct.email:
            return Result(False, "bad_login", "Type your Gmail address exactly to confirm.")
        notes = []
        try:
            cloud = self.cloud_for(acct)
            if cloud.signed_in:
                ok, msg = cloud.delete_data()
                notes.append("Your cloud backup was deleted." if ok else "The cloud backup couldn't be deleted: " + msg)
                cloud.sign_out()
        except Exception:                                          # noqa: BLE001
            notes.append("The cloud backup couldn't be reached, so it may still exist.")
        try:
            self._g().disconnect()
        except Exception:                                          # noqa: BLE001
            pass
        uid, owner = acct.id, acct.is_owner
        self.db.end_all_sessions(uid)
        session_store.clear()
        userctx.wipe(uid, owner)
        if userctx.pending_wipes():
            notes.append("A few files were still open, so EV will remove them the next time it starts.")
        try:
            from core import carry_over
            carry_over.purge(uid, owner)
        except Exception:                                          # noqa: BLE001
            pass
        self.db.delete(uid)
        try:
            from core import cloud as _cloud
            _cloud.reset()
        except Exception:                                          # noqa: BLE001
            pass
        personalise.clear_current()
        userctx.clear()
        self.account, self.token, self.remembered = None, "", False
        return Result(True, message="Your EV account and everything saved for it on this PC were deleted.", notes=notes)


# ------------------------------------------------------------------ helpers
def _policy_error(password: str, acct: Account) -> str | None:
    from core import passwords
    return passwords.check_policy(password, acct.email, acct.full_name)


def _answers_from_defaults(saved: dict) -> dict:
    """The setup screens' first choices when nobody's settings should be borrowed."""
    return {
        "language": "en", "timezone": po.local_timezone(), "theme": "dark", "personality": "default",
        "response_style": "conversational", "voice": "", "voice_on": True, "interests": [],
        "startup": {"with_windows": False, "in_tray": bool(saved.get("start_in_tray", True)), "briefing": False},
        "notify": {"care": True, "device": True, "updates": True},
    }
