"""
core/personalise.py
-------------------
Makes EV feel like it belongs to the person who signed in. The answers from the setup screens become real settings
(theme, personality, voice, language, reply style, start-up and notification choices, which home buttons are big),
EV greets the person by name, and the AI is told how to talk to them.

The answers live with the account (core/accounts.py profile) so a new PC can rebuild the same setup from the cloud
copy; the settings themselves are written to this person's own user_prefs file.
"""
from __future__ import annotations

import json
from datetime import datetime

from core import profile_options as po
from core import user_prefs

_current: dict = {}                 # who EV is talking to: set at sign-in, cleared at sign-out


# ------------------------------------------------------------------ who is signed in
def set_current(account) -> None:
    prof = account.profile or {}
    _current.clear()
    _current.update({"name": account.full_name, "first": account.first_name, "nickname": prof.get("nickname", ""),
                     "height_cm": prof.get("height_cm"), "weight_kg": prof.get("weight_kg"),
                     "country": prof.get("country", ""), "age_range": prof.get("age_range", "")})


def clear_current() -> None:
    _current.clear()


def current_first_name() -> str:
    return _current.get("first", "")


# ------------------------------------------------------------------ the setup answers
def default_answers() -> dict:
    """Starting choices for the setup screens: what is already set, so pressing Next keeps today's settings."""
    from core import autostart
    try:
        with_windows = bool(autostart.is_enabled())
    except Exception:
        with_windows = False
    lang = user_prefs.get("language")
    return {
        "language": lang if lang in po.LANGUAGE_CODES else "en",
        "timezone": po.local_timezone(),
        "theme": user_prefs.get("theme") if user_prefs.get("theme") in ("dark", "light") else "dark",
        "personality": user_prefs.get("personality"),
        "response_style": user_prefs.get("response_style"),
        "voice": user_prefs.get("ev_voice"),
        "voice_on": bool(user_prefs.get("speak_replies")),
        "interests": [],
        "startup": {"with_windows": with_windows, "in_tray": bool(user_prefs.get("start_in_tray")),
                    "briefing": bool(user_prefs.get("briefing_on_start"))},
        "notify": {"care": bool(user_prefs.get("baymax_care")),
                   "device": bool(user_prefs.get("usb_alert")) and bool(user_prefs.get("battery_alerts")),
                   "updates": bool(user_prefs.get("auto_check_updates"))},
    }


def interest_sizes(interests) -> dict:
    """Home buttons for the chosen interests become large; everything else keeps the size it has."""
    sizes: dict = {}
    for key, _label, buttons in po.INTERESTS:
        if key in (interests or ()):
            for b in buttons:
                sizes[b] = "L"
    return sizes


def prefs_from_answers(answers: dict) -> dict:
    """The user_prefs keys the answers imply (only keys that were answered)."""
    a = po.clean_profile(answers)
    out: dict = {}
    if "theme" in a:
        out["theme"] = a["theme"]
    if "personality" in a:
        out["personality"] = a["personality"]
    if "response_style" in a:
        out["response_style"] = a["response_style"]
    if "language" in a:
        out["language"] = a["language"]
    if "voice" in a:
        out["ev_voice"] = a["voice"]
    if "voice_on" in a:
        out["speak_replies"] = a["voice_on"]
    st = a.get("startup") or {}
    if "in_tray" in st:
        out["start_in_tray"] = st["in_tray"]
        if st["in_tray"]:
            out["minimize_to_tray"] = True               # hidden start needs the tray
    if "briefing" in st:
        out["briefing_on_start"] = st["briefing"]
    nt = a.get("notify") or {}
    if "care" in nt:
        out["baymax_care"] = nt["care"]
    if "device" in nt:
        out["usb_alert"] = nt["device"]
        out["battery_alerts"] = nt["device"]
    if "updates" in nt:
        out["auto_check_updates"] = nt["updates"]
    return out


def apply_answers(answers: dict) -> dict:
    """Writes the settings for the signed-in person. Returns what was changed (for the 'setting up' screen)."""
    changed = prefs_from_answers(answers)
    for key, value in changed.items():
        try:
            user_prefs.set_value(key, value)
        except KeyError:
            pass
    sizes = interest_sizes(po.clean_profile(answers).get("interests"))
    if sizes:
        try:
            cur = json.loads(user_prefs.get("home_sizes") or "{}")
            cur = cur if isinstance(cur, dict) else {}
        except ValueError:
            cur = {}
        cur.update(sizes)
        user_prefs.set_value("home_sizes", json.dumps(cur))
        changed["home_sizes"] = cur
    return changed


def apply_windows_startup(answers: dict) -> tuple[bool, str]:
    """'Start EV with Windows' is a Windows setting, not a preference, so it is applied separately."""
    want = (po.clean_profile(answers).get("startup") or {}).get("with_windows")
    if want is None:
        return True, ""
    try:
        from core import autostart
        if autostart.is_enabled() == bool(want):
            return True, ""
        return autostart.set_enabled(bool(want))
    except Exception as e:                                                  # noqa: BLE001
        return False, f"Couldn't change Start with Windows: {e}"


# ------------------------------------------------------------------ speaking and prompting
def greeting(first_name: str = "", now: datetime | None = None) -> str:
    hour = (now or datetime.now()).hour
    part = "Good morning" if 5 <= hour < 12 else "Good afternoon" if 12 <= hour < 17 else "Good evening" if 17 <= hour < 22 else "Hello"
    first = first_name or current_first_name()
    return f"{part}, {first}." if first else f"{part}."


def voices_for(language: str) -> tuple:
    """(voice id, label) choices for a language. English offers EV's usual list."""
    if language in ("", "en") or language not in po.LANGUAGE_CODES:
        from core import voices
        return tuple(voices.VOICE_CHOICES)
    for code, _name, vs in po.LANGUAGES:
        if code == language:
            return tuple(vs)
    return ()


def default_voice(language: str) -> str:
    """The voice EV starts with for a language ('' keeps the voice from the .env file for English)."""
    if language in ("", "en"):
        return ""
    vs = voices_for(language)
    return vs[0][0] if vs else ""


def prompt_addition() -> str:
    """Added to the AI's instructions on every request: who the person is and how they like answers."""
    parts = []
    first = _current.get("first")
    if first:
        parts.append(f"The person you are helping is called {first}. Use their name sparingly and naturally.")
    lang = str(user_prefs.get("language") or "en")
    if lang != "en" and lang in po.LANGUAGE_NAMES_EN:
        parts.append(f"Reply in {po.LANGUAGE_NAMES_EN[lang]} unless the user writes in or asks for another language.")
    style = str(user_prefs.get("response_style") or "")
    if style in po.STYLE_HINTS:
        parts.append(po.STYLE_HINTS[style])
    h, w = _current.get("height_cm"), _current.get("weight_kg")
    if h or w:
        bits = ", ".join(x for x in (f"height {h} cm" if h else "", f"weight {w} kg" if w else "") if x)
        parts.append(f"The user allowed EV to know their body details ({bits}). Use them only for health, fitness "
                     "or Baymax questions, and never repeat them otherwise.")
    return ("\n\n" + " ".join(parts)) if parts else ""
