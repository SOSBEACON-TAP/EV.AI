"""
core/user_prefs.py
--------------------
Small persistent store for the toggles in Settings (theme, speak replies,
always-on-top, auto-clearing __pycache__). Saved as data/user_prefs.json
next to the app — separate from .env, which is for secrets/provider
config you edit by hand, not for things a settings dialog flips.

Standard library only, and deliberately no import of config.py: main.py
reads this before anything else is imported (it decides whether Python
is even allowed to write __pycache__ files), so it has to be cheap and
self-contained. Reads never raise — a missing or corrupt file just means
defaults.
"""

import json
import os
import sys
import threading
import time
from pathlib import Path

from core import userctx

DEFAULTS = {
    "theme": "dark",             # "dark" | "light"
    "speak_replies": True,       # read replies aloud (TTS)
    "always_on_top": False,      # keep the main window above other apps
    "auto_clear_pycache": True,  # no __pycache__ folders left behind
    "minimize_to_tray": True,    # closing the window hides to the system tray
    "global_hotkey": True,       # Ctrl+Alt+E shows/hides EV from anywhere
    "briefing_on_start": False,  # read out a morning briefing when EV opens
    "offline_first": False,      # answer simple commands locally before asking the AI
    "mode_transitions": True,    # the screen dissolves slowly into a mode's colours (and Ultron's glitch)
    "profile": "Default",        # last applied profile name
    "auto_check_updates": True,  # quietly look for a newer version when EV opens
    "start_in_tray": False,      # launch hidden in the tray (needs minimize_to_tray)
    "contacts_last_sync": 0.0,   # when Google contacts were last copied in automatically
    "observe_lock_epoch": 0,     # bumped when everyone must unlock Observation mode again
    "observe_unlocked": False,   # Observation mode (Edith) stays locked until the unlock word is typed
    "observe_interval_s": 20,    # how often Observation mode glances at the screen
    "context_aware": False,       # look at which program is in front and offer help now and then (off until you turn it on)
    "compute_scopes": {},        # Compute: what the phone may do (a scope set to false is refused); empty = everything allowed
    "call_service": "https://meet.jit.si",   # Friends: the video-call website that call rooms are opened on
    "call_route": "auto",        # Call phone: auto (Phone Link if installed, else the phone, else WhatsApp) | computer | phone | whatsapp
    "compute_minutes": 30,       # Compute: how long one allowed session lasts
    "trust_level": "balanced",   # careful | balanced | trusting: how much EV may do without asking (EV BRAIN)
    "tars_humor": 75,            # Tars mode: how funny (percent)
    "tars_honesty": 90,          # Tars mode: how blunt (percent)
    # -- hand-gesture control (Video mode); see core/gesture_engine.py -----
    "gestures_enabled": True,          # master switch for gesture ACTIONS (camera/HUD keep running)
    "gesture_swipe_distance": 0.25,    # how far a swipe must travel (fraction of the picture)
    "gesture_swipe_cooldown": 0.6,     # seconds between swipes
    "gesture_zoom_step": 0.06,         # how far the hands must move together/apart per zoom step
    "gesture_zoom_cooldown": 0.12,     # seconds between zoom steps
    "gesture_volume_distance": 0.14,   # how far the hand must move up/down for a volume step
    "gesture_volume_cooldown": 0.3,   # seconds between volume steps
    "gesture_volume_step": 5,          # percent per volume step
    "gesture_hold_time": 0.7,          # seconds to hold 1/2/3 fingers
    "gesture_finger_cooldown": 0.8,    # seconds before 1/2/3 fingers can fire again
    "gesture_pause_hold": 1.0,         # seconds to hold an open palm to pause
    "gesture_resume_mode": "fist",     # "fist" or "palm": what resumes recognition
    "gesture_resume_hold": 1.5,        # seconds to hold that gesture to resume
    "seen_gesture_guide": False,       # the gesture cheat-sheet has been shown once
    # -- personality ---------------------------------------------------------
    "personality": "default",          # "default" | "professional" | "friendly" | "humorous"
    "voice_per_personality": True,     # each personality speaks with its own voice
    "voice_professional": "en-US-GuyNeural",
    "voice_friendly": "en-US-AriaNeural",
    "voice_humorous": "en-US-DavisNeural",
    # -- Focus Mode ----------------------------------------------------------
    "chrome_bridge": True,         # let the EV AI Chrome extension connect (this PC only)
    "voice_wake_required": False,      # START VOICE: False = every sentence is a command; True = only after "Hey EV"
    "baymax_care": True,               # Baymax mode: gentle water / break / sleep reminders
    "ultron_ui": False,                # Ultron mode (red look + colder personality) was on at last exit
    "home_lat": 0.0,                   # location you typed for the Location radar (0 = not set)
    "home_lon": 0.0,
    "home_name": "",
    "game_warned": False,              # the auto-clicker anti-cheat warning was shown
    "usb_alert": True,                 # announce USB drives plugged in to this PC
    "home_hidden": "",                 # home-screen buttons you removed (comma-separated keys)
    "home_sizes": "{}",                # per-button size: {"normal": "L", ...} (S, M or L)
    "battery_alerts": True,            # speak a warning when the battery is low and unplugged
    "long_term_memory": True,          # keep a condensed summary of older chats on this PC
    "start_menu_target": "",           # where EV_AI.exe was when its Start menu entry was made
    "jarvis_ui": False,                # the yellow Jarvis look + tools is switched on
    "device_id": "",                   # secret id from the connected phone's device code
    "device_server": "",               # alert server (blank = ntfy.sh)
    "call_on_shutdown": True,          # call that phone if the PC shuts down mid-task
    "focus_chain": "focus mode",       # saved Quick Action to run when Focus Mode starts
    "focus_blocked": "youtube, scratch, discord",   # sites / apps to block while focusing
    "focus_action": "close",           # "close" the distraction, or just "warn"
    # -- App Usage Insights ----------------------------------------------------
    "usage_tracking": True,            # record which app is in front (local only)
    "mail_relay_ok": False,            # the user agreed to send email through EV's shared mail service
    "mail_relay_url": "",              # address of that service (blank = the built-in one)
    "parent_email": "",                # Insights: where SEND REPORT goes (typed in by the user)
    "parent_email2": "",               # Insights: an optional second address that gets the same report
    "parent_report_weekly": True,      # send the week report automatically every 7 days once an address is saved
    "parent_report_last": "",
    "parent_report_period": "week",   # what SEND REPORT NOW covers: today, yesterday, week or month
    "spotify_ad_mute": False,          # turn Spotify's own volume off while one of its ads plays (Windows only)
    "web_tracking": True,              # record time per website from the Chrome extension (local only)
    "usage_excluded": "",              # programs never recorded, comma separated
    # -- File Finder -------------------------------------------------------------
    "finder_folders": "",              # extra folders to search (semicolon separated)
    # -- sending -------------------------------------------------------------------
    "confirm_before_sending": False,   # ask "are you sure?" before sending email / WhatsApp
    # -- personalization -----------------------------------------------------
    "font_scale": 100,                 # interface text size, percent
    "window_opacity": 100,             # main window opacity, percent (60-100)
    "custom_accent1": "#F0465A",       # custom theme: left/status accent
    "custom_accent2": "#3C8CF0",       # custom theme: right/action accent
    "custom_bg": "#10131E",            # custom theme: background
    "presets_json": "{}",              # saved looks: name -> settings
    # -- your EV account (chosen on first start, editable in Settings) ---------------------
    "language": "en",                  # the language EV answers in ("en", "hi", "es", ...)
    "response_style": "conversational",  # "short" | "conversational" | "detailed" | "technical"
    "ev_voice": "",                    # EV's own voice picked at setup (an Edge voice id); blank = the voice in .env
}

GESTURE_KEYS = tuple(k for k in DEFAULTS if k.startswith("gesture"))


def _root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def _path() -> Path:
    return userctx.resolve(_root() / "data" / "user_prefs.json")       # a private folder for every account but the first


def _backup_path() -> Path:
    return _path().with_name("user_prefs.bak.json")


def _roam_path():
    """A third copy outside the app folder (%APPDATA%\\EV_AI), so replacing or moving the
    app folder during an update can never wipe the settings. EV_PREFS_ROAM overrides (tests)."""
    override = os.environ.get("EV_PREFS_ROAM")
    if override:
        return userctx.roam_variant(Path(override))
    if sys.platform == "win32" and os.environ.get("APPDATA"):
        return userctx.roam_variant(Path(os.environ["APPDATA"]) / "EV_AI" / "user_prefs.json")
    return None


def _write_roam(data: dict) -> None:
    roam = _roam_path()
    if roam is None:
        return
    try:
        roam.parent.mkdir(parents=True, exist_ok=True)
        tmp = roam.with_name("user_prefs.tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(tmp, roam)
    except OSError:
        pass


def _read_stored():
    """The saved settings as a dict, or None when nothing readable exists.
    Falls back to the backup copy, then the copy kept outside the app folder."""
    candidates = [_path(), _backup_path()]
    roam = _roam_path()
    if roam is not None:
        candidates.append(roam)
    for path in candidates:
        for _ in range(3):                       # antivirus / an update can hold the file for a moment
            try:
                stored = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(stored, dict) and stored:
                    if path is not candidates[0] and not _SEEDED:
                        _seed_local(stored)
                    elif path is candidates[0] and roam is not None and not roam.exists():
                        _write_roam(stored)          # first run of this version: make the outside copy now
                    return stored
                break
            except FileNotFoundError:
                break
            except (OSError, ValueError):
                time.sleep(0.05)
    return None


_SEEDED = False


def _seed_local(stored: dict) -> None:
    """The main file was missing/unreadable but another copy had the settings: put them back."""
    global _SEEDED
    _SEEDED = True
    path = _path()
    if path.exists():
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name("user_prefs.tmp")
        tmp.write_text(json.dumps(stored, indent=2), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        pass


def _fits(value, default) -> bool:
    if isinstance(default, bool):
        return isinstance(value, bool)
    if isinstance(default, float):               # 1 saved for 1.0 is still a number
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, type(default)) and not isinstance(value, bool)


_MISSING = object()


def _coerce(value, default):
    """A saved value in a slightly different form (5.0 for 5, "5" for 5, "true" for True) is converted instead of
    being thrown away, so a setting never snaps back to its default only because it was saved by another build."""
    if _fits(value, default):
        return float(value) if isinstance(default, float) else value
    try:
        if isinstance(default, bool):
            if isinstance(value, str) and value.strip().lower() in ("true", "false", "1", "0", "yes", "no", "on", "off"):
                return value.strip().lower() in ("true", "1", "yes", "on")
            if isinstance(value, int) and value in (0, 1):
                return bool(value)
        elif isinstance(default, int):
            if isinstance(value, float) and value == int(value):
                return int(value)
            if isinstance(value, str):
                return int(float(value.strip()))
        elif isinstance(default, float):
            if isinstance(value, str):
                return float(value.strip())
        elif isinstance(default, str):
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return str(value)
        elif isinstance(default, dict) and isinstance(value, str):
            out = json.loads(value)
            return out if isinstance(out, dict) else _MISSING
    except (ValueError, TypeError, OverflowError):
        pass
    return _MISSING


def load() -> dict:
    prefs = dict(DEFAULTS)
    stored = _read_stored()
    if stored:
        dropped = []
        for key, default in DEFAULTS.items():
            if key in stored:
                value = _coerce(stored[key], default)
                if value is _MISSING:
                    dropped.append(key)
                else:
                    prefs[key] = value
        if dropped:
            _note_dropped(dropped)
    return prefs


_WATCHED = ("minimize_to_tray", "start_in_tray", "global_hotkey", "always_on_top", "offline_first", "mode_transitions",
            "briefing_on_start", "battery_alerts", "usb_alert", "observe_interval_s", "auto_check_updates", "theme",
            "speak_replies")


def log_start() -> None:
    """One line per start in data/prefs_history.txt: the version, which file the settings came from, and the
    values of the main switches (never secrets). If settings seem to reset after an update, this shows when."""
    try:
        from app_version import BUILD, VERSION
    except Exception:                                          # noqa: BLE001
        VERSION, BUILD = "?", "?"
    src = "none"
    for name, path in (("main", _path()), ("backup", _backup_path()), ("roam", _roam_path())):
        try:
            if path is not None and path.is_file() and path.stat().st_size > 2:
                src = name
                break
        except OSError:
            pass
    p = load()
    line = (time.strftime("%Y-%m-%d %H:%M:%S ") + f"v{VERSION}/{BUILD} from={src} "
            + " ".join(f"{k}={p[k]}" for k in _WATCHED))
    f = _path().with_name("prefs_history.txt")
    try:
        old = f.read_text(encoding="utf-8").splitlines()[-199:] if f.exists() else []
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("\n".join(old + [line]) + "\n", encoding="utf-8")
    except OSError:
        pass


_NOTED = set()


def _note_dropped(keys: list) -> None:
    """Writes the names of saved settings that could not be read to data/prefs_dropped.txt (once per start), so a
    reported reset can be traced. Values are not written."""
    new = [k for k in keys if k not in _NOTED]
    if not new:
        return
    _NOTED.update(new)
    try:
        f = _path().with_name("prefs_dropped.txt")
        f.parent.mkdir(parents=True, exist_ok=True)
        with f.open("a", encoding="utf-8") as fh:
            fh.write(time.strftime("%Y-%m-%d %H:%M:%S ") + ", ".join(new) + "\n")
    except OSError:
        pass


def get(key: str):
    return load()[key]


_WRITE_LOCK = threading.RLock()        # the contacts sync thread and the window both write settings


def set_value(key: str, value) -> None:
    if key not in DEFAULTS:
        raise KeyError(key)
    with _WRITE_LOCK:
        _set_value_locked(key, value)


def _set_value_locked(key: str, value) -> None:
    stored = _read_stored()
    path = _path()
    if stored is None and path.exists():
        try:                                     # corrupt (not just busy): keep it aside and start a fresh file
            os.replace(path, path.with_name("user_prefs.corrupt.json"))
        except OSError:
            print("[EV AI] Settings file busy right now; not overwriting it.")
            return                               # never replace real settings with defaults
    prefs = load()
    prefs[key] = value
    data = dict(stored or {})                    # keep keys this version doesn't know (newer/older builds)
    data.update(prefs)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            try:
                _backup_path().write_bytes(path.read_bytes())
            except OSError:
                pass
        tmp = path.with_name("user_prefs.tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(tmp, path)                    # atomic: a crash can't leave half a file
        _write_roam(data)
    except OSError as e:
        print(f"[EV AI] Couldn't save preferences: {e}")
