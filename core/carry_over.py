"""
core/carry_over.py
------------------
Keeps your settings when you download a new EV AI build into a NEW folder.

EV AI keeps its settings (.env with your keys, data/ with preferences, contacts, Google sign-in,
history, and database/) in the folder it runs from. The in-app updater keeps them, but a freshly
downloaded zip extracted somewhere else starts empty. So while EV runs it keeps a copy in your
Windows profile (%APPDATA%\\EV_AI\\carry), and the first time a new folder starts it gets back
any file it does not have yet. Existing files are never overwritten by a restore.

Standard library only: main.py calls restore() before anything else is imported.
"""
import atexit
import os
import shutil
import sqlite3
import sys
import threading
import time
from pathlib import Path

MARKER = "carry_done.txt"                        # inside data/: this folder has been restored once
_DIRS = ("data", "database")
_FILES = (".env",)
# Never carried: update helper files, screenshots, and the big live browser profiles (re-login needed)
_SKIP_IN_DATA = {"update_stage", "update_backup", "apply_update.bat", "update_busy.txt",
                 "update_pending.json", "update_log.txt", "screenshots",
                 "browser_profile", "whatsapp_profile", "shortcuts_made.flag",
                 "com.sosbeacon.evai.json", "hosts.backup", MARKER}


def app_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def store_dir() -> Path:
    override = os.environ.get("EV_CARRY_DIR")
    if override:
        return Path(override)
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
        return base / "EV_AI" / "carry"
    return Path.home() / ".ev_ai" / "carry"


def _skipped(rel: Path) -> bool:
    parts = rel.parts
    if parts and parts[-1].endswith(("-journal", "-wal", "-shm")):
        return True                                # a half-finished database transaction must never be restored
    if len(parts) >= 2 and parts[0] == "data" and parts[1] in _SKIP_IN_DATA:
        return True
    # the same live browser profiles inside another account's private folder: data/users/<id>/<name>
    return len(parts) >= 4 and parts[0] == "data" and parts[1] == "users" and parts[3] in _SKIP_IN_DATA


def _files(base: Path):
    for name in _FILES:
        p = base / name
        if p.is_file():
            yield p
    for d in _DIRS:
        top = base / d
        if not top.is_dir():
            continue
        for p in top.rglob("*"):
            if p.is_file() and not _skipped(p.relative_to(base)):
                yield p


def _copy(src: Path, dest: Path) -> bool:
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix.lower() in (".db", ".sqlite", ".sqlite3"):
            try:                                   # a consistent copy even while EV has the file open
                a = sqlite3.connect(f"file:{src.as_posix()}?mode=ro", uri=True)
                b = sqlite3.connect(str(dest))
                with b:
                    a.backup(b)
                a.close(); b.close()
                return True
            except Exception:
                pass
        shutil.copy2(src, dest)
        return True
    except OSError:
        return False


def restore(root: Path | None = None, store: Path | None = None) -> int:
    """Copy back files the folder doesn't have yet. Runs once per folder. Returns how many."""
    root = Path(root) if root else app_root()
    store = Path(store) if store else store_dir()
    marker = root / "data" / MARKER
    n = 0
    try:
        if marker.exists() or not store.is_dir():
            return 0
        for src in _files(store):
            dest = root / src.relative_to(store)
            if not dest.exists() and _copy(src, dest):
                n += 1
        if n == 0 and not any(True for _ in _files(store)):
            return 0                       # store was still empty: try again next start
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("settings carried over from the previous copy\n", encoding="utf-8")
    except Exception:
        pass
    return n


def backup(root: Path | None = None, store: Path | None = None) -> int:
    """Refresh the copy in the profile folder with anything new or changed. Returns how many."""
    root = Path(root) if root else app_root()
    store = Path(store) if store else store_dir()
    n = 0
    try:
        for src in _files(root):
            dest = store / src.relative_to(root)
            try:
                same = dest.exists() and dest.stat().st_size == src.stat().st_size \
                    and dest.stat().st_mtime >= src.stat().st_mtime
            except OSError:
                same = False
            if not same and _copy(src, dest):
                n += 1
    except Exception:
        pass
    return n


def start_background(interval_seconds: int = 600) -> None:
    """Keep the copy fresh while EV runs (first copy 20 seconds after start, then every 10 minutes)."""
    if not getattr(sys, "frozen", False) and not os.environ.get("EV_CARRY_FORCE"):
        return                                         # running from source: the folder is stable

    def loop():
        time.sleep(20)
        while True:
            backup()
            time.sleep(interval_seconds)

    threading.Thread(target=loop, daemon=True, name="carry-over").start()
    atexit.register(backup)


def purge(uid: str, owner: bool, store: Path | None = None) -> int:
    """Removes one deleted account's files from the carry copy, so a restore can't bring them back.
    (accounts.db is dropped too; the next backup() copies the current one.)"""
    store = Path(store) if store else store_dir()
    n = 0
    try:
        from core import userctx
        targets = [store / "data" / "accounts.db"]
        if owner:
            targets += [store / "data" / name for name in userctx.PERSONAL_DATA_FILES]
            targets += [store / "database" / name for name in userctx.PERSONAL_DB_FILES]
        elif userctx.valid_id(uid):
            targets += [store / "data" / "users" / uid, store / "database" / "users" / uid]
        for t in targets:
            try:
                if t.is_dir():
                    shutil.rmtree(t, ignore_errors=True)
                    n += 1
                elif t.exists():
                    t.unlink()
                    n += 1
            except OSError:
                pass
    except Exception:
        pass
    return n
