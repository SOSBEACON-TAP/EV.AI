"""
core/userctx.py
---------------
Which EV account is signed in, and where that person's files live.

The first account made on a PC (the "owner") keeps using the folders EV AI has always used (data/ and
database/), so nothing that already exists has to move. Every other account gets a private folder of
its own inside them: data/users/<id>/ and database/users/<id>/. Anything that stores personal data asks
resolve() for its path instead of building it by hand, so each person only ever sees their own files.

Machine-wide files (the account list itself, security history, Karen, usage counters, face check) are not
personal and are never redirected.

Standard library only: core/user_prefs.py imports this before anything else.
"""
from __future__ import annotations

import os
import re
import shutil
import sys
import threading
from pathlib import Path

_ID = re.compile(r"[0-9a-f]{32}")
_lock = threading.Lock()
_state = {"id": "", "owner": True}
_root_override: Path | None = None            # tests only
_hooks: list = []                             # called when the signed-in person changes (see on_change)

# Files that belong to a person, not to the PC (these are what a data wipe removes).
PERSONAL_DATA_FILES = (
    "user_prefs.json", "user_prefs.bak.json", "user_prefs.corrupt.json", "personal.json", "contacts.json",
    "wa_numbers.json", "spaces.json", "scheduled_sends.json", "replay.json", "phone_shorts.json", "macros.json",
    "habits.json", "google_token.json", "friends.json", "convo_summary.json", "cloud_session.json", "baymax.json",
    "game_profiles.json", "game_stats.json", "profile_avatar.png", "whatsapp_profile", "browser_profile",
    "automation_history.jsonl", "conversations",
)
PERSONAL_DB_FILES = ("memory.db", "memory.db-journal", "bookmarks.json")


# ------------------------------------------------------------------ folders
def root() -> Path:
    if _root_override is not None:
        return _root_override
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def data_dir() -> Path:
    return root() / "data"


def database_dir() -> Path:
    return root() / "database"


def state_dir() -> Path:
    """A per-Windows-user folder outside the app folder (survives updates): %APPDATA%\\EV_AI.
    EV_STATE_DIR overrides it (tests); other systems use ~/.ev_ai."""
    override = os.environ.get("EV_STATE_DIR")
    if override:
        return Path(override)
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming")) / "EV_AI"
    return Path.home() / ".ev_ai"


def use_root_for_tests(path: Path | None) -> None:
    global _root_override
    _root_override = Path(path) if path is not None else None


# ------------------------------------------------------------------ who is signed in
def valid_id(uid: str) -> bool:
    return bool(uid) and bool(_ID.fullmatch(uid))


def on_change(fn) -> None:
    """Registers fn() to run whenever the signed-in person changes (and just before their files are wiped), so a module
    that keeps a database open, or remembers a path it worked out earlier, can let go and start again on the next use."""
    if fn not in _hooks:
        _hooks.append(fn)


def _changed() -> None:
    for fn in list(_hooks):
        try:
            fn()
        except Exception:                     # noqa: BLE001 - one module's trouble must not stop the others
            pass


def set_user(uid: str, owner: bool) -> None:
    """Make `uid` the signed-in account. `owner` accounts keep the classic data/ database/ folders."""
    if not valid_id(uid):
        raise ValueError("bad account id")
    with _lock:
        _state["id"], _state["owner"] = uid, bool(owner)
    _changed()


def clear() -> None:
    with _lock:
        _state["id"], _state["owner"] = "", True
    _changed()


def current_id() -> str:
    return _state["id"]


def signed_in() -> bool:
    return bool(_state["id"])


def is_owner() -> bool:
    return _state["owner"] or not _state["id"]


# ------------------------------------------------------------------ paths
def _same(a: Path, b: Path) -> bool:
    return os.path.normcase(os.path.normpath(str(a))) == os.path.normcase(os.path.normpath(str(b)))


def _private(base: Path, uid: str) -> Path:
    return base / "users" / uid


def resolve(path) -> Path:
    """Where `path` really is for the signed-in person.

    A file directly inside data/ or database/ moves into that person's private folder when they are not the
    owner. Anything else (another folder, a test's temp file, nobody signed in, the owner) is returned as is."""
    p = Path(path)
    uid = _state["id"]
    if not uid or _state["owner"]:
        return p
    for base in (data_dir(), database_dir()):
        if _same(p.parent, base):
            return _private(base, uid) / p.name
    return p


def roam_variant(path: Path | None) -> Path | None:
    """The outside-the-app-folder copy of a file, kept apart per person the same way."""
    if path is None:
        return None
    uid = _state["id"]
    if not uid or _state["owner"]:
        return path
    return path.parent / "users" / uid / path.name


# ------------------------------------------------------------------ removing a person's data
def _rm(p: Path, failed: list | None = None) -> int:
    """Removes a file or folder. What can't be removed right now (Windows keeps files that are open) is noted in
    `failed` so it can be removed the next time EV starts."""
    try:
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
            if p.exists():
                if failed is not None:
                    failed.append(str(p))
                return 0
            return 1
        if p.exists():
            p.unlink()
            return 1
    except OSError:
        if failed is not None:
            failed.append(str(p))
    return 0


def wipe(uid: str, owner: bool) -> int:
    """Deletes everything personal that belongs to this account. Returns how many items were removed.
    The owner's files sit directly in data/ and database/; anyone else's are in their private folder."""
    if not valid_id(uid):
        return 0
    _changed()                                   # databases held open by the running app are closed first
    n = 0
    failed: list = []
    if owner:
        for name in PERSONAL_DATA_FILES:
            n += _rm(data_dir() / name, failed)
        for name in PERSONAL_DB_FILES:
            n += _rm(database_dir() / name, failed)
        n += _rm(state_dir() / "user_prefs.json", failed)
    else:
        n += _rm(_private(data_dir(), uid), failed)
        n += _rm(_private(database_dir(), uid), failed)
    n += _rm(_private(state_dir(), uid), failed)
    if failed:
        _remember_pending(failed)
    return n


# ------------------------------------------------------------------ files that were in use when a wipe ran
def _pending_file() -> Path:
    return state_dir() / "pending_wipe.json"


def _remember_pending(paths: list) -> None:
    import json
    try:
        old = json.loads(_pending_file().read_text(encoding="utf-8"))
        old = [str(x) for x in old] if isinstance(old, list) else []
    except (OSError, ValueError):
        old = []
    try:
        _pending_file().parent.mkdir(parents=True, exist_ok=True)
        _pending_file().write_text(json.dumps(sorted(set(old) | set(map(str, paths)))), encoding="utf-8")
    except OSError:
        pass


def pending_wipes() -> int:
    """How many files are still waiting to be removed at the next start."""
    import json
    try:
        data = json.loads(_pending_file().read_text(encoding="utf-8"))
        return len(data) if isinstance(data, list) else 0
    except (OSError, ValueError):
        return 0


def _allowed_pending(p: Path) -> bool:
    """Only a person's own files may be removed from this list, whatever the list says (it is a plain file on disk)."""
    try:
        p = p.resolve()
        for base in (data_dir(), database_dir(), state_dir()):
            base = base.resolve()
            if p.parent == base and (p.name in PERSONAL_DATA_FILES or p.name in PERSONAL_DB_FILES or p.name == "user_prefs.json"):
                return True
            users = base / "users"
            if users in p.parents and valid_id(p.relative_to(users).parts[0]):
                return True
    except (OSError, ValueError):
        pass
    return False


def finish_pending_wipes(owner_exists: bool = False) -> int:
    """Run at start-up, before anything opens the files: removes what an earlier wipe couldn't. Returns how many.
    owner_exists: a new owner has registered since, so entries naming the classic (owner) files are forgotten, not deleted:
    those paths now belong to someone else."""
    import json
    try:
        data = json.loads(_pending_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    if not isinstance(data, list):
        return 0
    left, done = [], 0
    for raw in data:
        p = Path(str(raw))
        if not _allowed_pending(p):
            continue                              # not ours to delete: forget it
        if owner_exists and "users" not in p.parts:
            continue                              # the owner's old file name, now the new owner's file
        if not p.exists() or _rm(p):
            done += 1
        else:
            left.append(str(p))
    try:
        if left:
            _pending_file().write_text(json.dumps(left), encoding="utf-8")
        else:
            _pending_file().unlink()
    except OSError:
        pass
    return done
