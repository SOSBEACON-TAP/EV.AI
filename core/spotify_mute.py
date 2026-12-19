"""
core/spotify_mute.py
----------------------
Turns Spotify's OWN volume off while one of its ads is playing, and back on when the music returns. Only Spotify's volume changes (the same
per-app slider you see in the Windows volume mixer); the rest of the computer keeps playing normally. EV does not touch Spotify's files,
connection or ads: the ad still plays, you just do not hear it.

How an ad is recognised: Spotify's window title is "Advertisement" (or just "Spotify") while an ad plays, and "Artist - Song" during music.
If Spotify was already muted by you, EV leaves it alone and never unmutes something it did not mute.
"""
from __future__ import annotations

import sys
import threading
import time

def is_ad(titles: list[str]) -> bool:
    """True when Spotify's window titles look like an ad (the caller also checks that audio is really playing).

    Music always shows "Artist - Song". An ad shows "Advertisement", or just "Spotify" / "Spotify Free" / "Spotify Premium"
    (the same title the idle window has, which is why the caller requires Spotify to be playing sound)."""
    clean = [(t or "").strip().lower() for t in titles]
    clean = [t for t in clean if t]
    if any(t.startswith("advertisement") for t in clean):
        return True
    if any(" - " in t or " \u2013 " in t or " \u2014 " in t for t in clean):      # a track is showing
        return False
    return any(t == "spotify" or (t.startswith("spotify ") and len(t) <= 24) for t in clean)


class AdMuter:
    """One tick = look at Spotify's titles and mute or unmute. The three callables make it testable without Windows."""

    def __init__(self, titles_fn, is_muted_fn, set_mute_fn, playing_fn=lambda: True):
        self.titles, self.is_muted, self.set_mute, self.playing = titles_fn, is_muted_fn, set_mute_fn, playing_fn
        self.we_muted = False

    def tick(self) -> str:
        titles = self.titles()
        if not titles:                      # Spotify is not running
            self.we_muted = False
            return "idle"
        ad = is_ad(titles) and self.playing()
        if ad and not self.we_muted:
            if self.is_muted():             # the user muted it: not ours to touch
                return "user-muted"
            self.set_mute(True)
            self.we_muted = True
            return "muted"
        if not ad and self.we_muted:
            self.set_mute(False)
            self.we_muted = False
            return "unmuted"
        return "ad" if ad else "music"

    def release(self) -> None:
        if self.we_muted:
            try:
                self.set_mute(False)
            except Exception:
                pass
            self.we_muted = False


# --------------------------------------------------------------------------- Windows backends
def _spotify_pids() -> set[int]:
    import psutil
    return {p.pid for p in psutil.process_iter(["name"]) if (p.info.get("name") or "").lower() == "spotify.exe"}


def _titles() -> list[str]:
    """Titles of Spotify's visible windows."""
    import ctypes
    from ctypes import wintypes
    pids = _spotify_pids()
    if not pids:
        return []
    user32 = ctypes.windll.user32
    out: list[str] = []
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids and user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                out.append(buf.value)
        return True
    user32.EnumWindows(proc(cb), 0)
    return out or [" "]                     # running but no titled window: treat as "running, not an ad"


def _sessions():
    from pycaw.pycaw import AudioUtilities
    return [s for s in AudioUtilities.GetAllSessions() if s.Process and s.Process.name().lower() == "spotify.exe"]


def _is_muted() -> bool:
    return any(s.SimpleAudioVolume.GetMute() for s in _sessions())


def _set_mute(on: bool) -> None:
    for s in _sessions():
        s.SimpleAudioVolume.SetMute(1 if on else 0, None)


def _playing() -> bool:
    """True when Spotify has an active audio session (so an idle window titled 'Spotify' is not mistaken for an ad)."""
    try:
        return any(s.State == 1 for s in _sessions())
    except Exception:
        return True


def diagnose() -> str:
    """Plain-text report of what EV sees right now (for the CHECK SPOTIFY button)."""
    if sys.platform != "win32":
        return "This check works on Windows only."
    lines = []
    try:
        import pycaw.pycaw, comtypes  # noqa: F401
    except Exception as e:
        return f"The audio parts (pycaw, comtypes) are missing: {e}"
    try:
        titles = _titles() if _spotify_pids() else []
    except Exception as e:
        return f"Could not read Spotify's windows: {e}"
    if not titles:
        return "Spotify is not running (no spotify.exe found)."
    lines.append("Spotify window titles: " + " | ".join(repr(t) for t in titles))
    try:
        ss = _sessions()
        lines.append(f"Spotify audio sessions: {len(ss)}, states: {[s.State for s in ss]}, muted: {_is_muted()}")
    except Exception as e:
        lines.append(f"Could not read Spotify's volume: {e}")
    lines.append("EV thinks an ad is playing: " + ("YES" if is_ad(titles) and _playing() else "no")
                 + ("   (watcher is running)" if _thread and _thread.is_alive() else "   (the watcher is NOT running)"))
    return "\n".join(lines)


_thread: threading.Thread | None = None
_stop = threading.Event()


def _loop() -> None:
    import comtypes
    comtypes.CoInitialize()
    m = AdMuter(_titles, _is_muted, _set_mute, _playing)
    try:
        while not _stop.wait(1.0):
            try:
                m.tick()
            except Exception:
                pass                         # Spotify closed mid-check, or audio device changed: try again next second
    finally:
        m.release()
        comtypes.CoUninitialize()


def start() -> bool:
    """Starts watching (Windows only). Returns False when it cannot run here."""
    global _thread
    if sys.platform != "win32":
        return False
    try:
        import comtypes  # noqa: F401
        import pycaw.pycaw  # noqa: F401
    except Exception:
        return False
    if _thread and _thread.is_alive():
        return True
    _stop.clear()
    import atexit
    atexit.register(stop)                    # closing EV in the middle of an ad gives Spotify its sound back
    _thread = threading.Thread(target=_loop, daemon=True, name="spotify-ad-mute")
    _thread.start()
    return True


def stop() -> None:
    _stop.set()
    if _thread:
        _thread.join(timeout=3)
