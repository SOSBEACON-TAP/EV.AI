"""
core/session_store.py
---------------------
The "stay signed in" token on this PC. After a sign-in that should be remembered, the random session token (the
account database only keeps its hash) is saved in %APPDATA%\\EV_AI\\session.bin, locked with Windows data
protection (core/secure_blob.py). At the next start the token is read back, checked against the database and, if
it is still valid, the person goes straight in. A logout, a password change or an expired token removes it.

Standard library only.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from core import secure_blob, userctx


def _file() -> Path:
    return userctx.state_dir() / "session.bin"


def save(token: str, uid: str, expires: float) -> bool:
    """Remembers the sign-in. False (and nothing written) when it can't be protected."""
    try:
        blob = secure_blob.protect(json.dumps({"t": token, "u": uid, "e": expires}).encode("utf-8"))
        if blob is None:
            clear()
            return False
        path = _file()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(blob)
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, path)
        return True
    except OSError:
        return False


def load() -> tuple[str, str, float] | None:
    """(token, account id, expiry) or None."""
    try:
        raw = secure_blob.unprotect(_file().read_bytes())
        if raw is None:
            return None
        d = json.loads(raw.decode("utf-8"))
        token, uid, exp = str(d["t"]), str(d["u"]), float(d["e"])
        return (token, uid, exp) if token and userctx.valid_id(uid) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def clear() -> None:
    for p in (_file(), _file().with_suffix(".tmp")):
        try:
            p.unlink()
        except OSError:
            pass
