"""
main.py
-------
EV AI entry point.

Startup sequence:
1. Load configuration
2. Show the startup screen (progress bar) and, if FACE_AUTH_ENABLED,
   verify the webcam sees the enrolled owner before continuing -> Stage 10
3. Start UI (MainWindow)
"""

import os
import signal
import sys
from pathlib import Path

# Ultron's RUN CODE: EV AI runs Python code with its own built-in Python, so nothing has to be installed.
# (core/... never imported here: this must stay tiny and quick.)
if len(sys.argv) >= 3 and sys.argv[1] == "--ev-run-script":
    import runpy
    import traceback
    for _name, _fd in (("stdout", 1), ("stderr", 2)):      # the windowed app has no console: use the pipe we were given
        if getattr(sys, _name) is None:
            try:
                setattr(sys, _name, open(_fd, "w", encoding="utf-8", errors="replace", closefd=False))
            except OSError:
                pass
    _script = sys.argv[2]
    sys.argv = [_script] + sys.argv[3:]
    sys.path.insert(0, str(Path(_script).resolve().parent))
    try:
        runpy.run_path(_script, run_name="__main__")
        _code = 0
    except SystemExit as _e:
        _code = _e.code if isinstance(_e.code, int) else (0 if _e.code is None else 1)
    except BaseException:
        traceback.print_exc()
        _code = 1
    sys.stdout.flush()
    sys.stderr.flush()
    sys.exit(_code)

# Started by Chrome's native messaging (the EV AI extension wants EV AI running): start the real app
# hidden and exit at once, before any heavy import. See core/native_host.py.
if any(a.startswith("chrome-extension://") for a in sys.argv[1:]):
    from core import native_host as _nh
    try:
        _nh.launch_background()
    finally:
        sys.exit(0)

# A new build extracted into a new folder: bring back the settings kept in the user's profile
# (core/carry_over.py, standard library only) before anything reads .env or data/.
if getattr(sys, "frozen", False):
    try:
        from core import carry_over as _carry_over
        _carry_over.restore()
    except Exception:
        pass

# Auto-delete __pycache__ (Settings toggle, on by default): stop Python
# from writing new bytecode caches for the rest of this run, and sweep
# out any that already exist. Must come before the project's other
# imports, which is when the caches would otherwise get written. Never
# allowed to stop EV.AI from starting.
from core import user_prefs as _user_prefs
try:
    if _user_prefs.get("auto_clear_pycache"):
        sys.dont_write_bytecode = True
        from core.pycache_cleaner import clear_pycache as _clear_pycache
        _clear_pycache(Path(__file__).resolve().parent)
except Exception:
    pass

# Installed before any other project module is imported, so even
# import-time prints (pygame's banner, warnings from optional deps,
# etc.) end up in the in-app log that Settings -> View Log shows —
# see core/log_buffer.py.
from core.log_buffer import install as _install_log_capture
_install_log_capture()

def _fatal_startup(exc: BaseException) -> None:
    """EV AI is a windowed program: if it cannot start there is nothing to see. Write the reason to data/startup_error.txt
    and show it, so "it does not open" always comes with an answer."""
    import traceback
    text = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    try:
        base = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
        (base / "data").mkdir(parents=True, exist_ok=True)
        (base / "data" / "startup_error.txt").write_text(text, encoding="utf-8")
    except Exception:
        pass
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, "EV AI could not start:\n\n" + text[-900:] + "\n\nThe full text is in data\\startup_error.txt",
                                         "EV AI", 0x10)
    except Exception:
        print(text)


try:
    from PySide6.QtCore import QTimer
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from config import settings
    from ui.main_window import MainWindow
    from ui.startup_screen import StartupScreen
    from ui.theme import apply_theme
except Exception as _e:
    _fatal_startup(_e)
    sys.exit(1)


def main() -> int:
    warnings = settings.validate()
    for w in warnings:
        print(f"[EV AI] Config warning: {w}")

    # Windows taskbar identity: without this the window is grouped under
    # pythonw.exe and shows the Python logo. Must match
    # scripts/create_shortcut.py so the pinned shortcut and the running
    # window are the same taskbar button.
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("EV.AI.Assistant")
        except Exception:
            pass

    try:
        from core import carry_over
        carry_over.start_background()
    except Exception:
        pass

    try:
        from core import user_prefs as _up
        _up.log_start()                          # data/prefs_history.txt: the switches at each start, to trace a reset
    except Exception:
        pass

    try:
        from core import autostart
        autostart.refresh()                      # "Start with Windows" must point at this exe, even after the folder moved
    except Exception:
        pass

    try:
        from app_version import BUILD as _build, VERSION as _version
        print(f"[EV AI] version {_version} build {_build}")
    except Exception:
        pass
    app = QApplication(sys.argv)
    app.setApplicationName(settings.APP_NAME)
    try:
        from core import native_host as _nh_closed
        app.aboutToQuit.connect(_nh_closed.mark_closed)      # the Chrome extension waits 10 minutes before starting EV AI again
    except Exception:
        pass
    if getattr(sys, "frozen", False) and _user_prefs.get("chrome_bridge"):
        try:
            from config import APP_ROOT as _r
            from core import native_host as _nh2
            _nh2.register(_r)                       # lets the Chrome extension start EV AI quietly
        except Exception:
            pass
    try:
        from config import APP_ROOT as _sc_root
        from core import shortcuts as _sc
        _sc.ensure_shortcuts(_sc_root)              # Desktop + Start menu icon, once
    except Exception:
        pass
    # If the update helper is still swapping files, don't start a second copy on top of it.
    if getattr(sys, "frozen", False):
        try:
            from core import updater as _upd
            from config import APP_ROOT as _root
            if _upd.update_in_progress(_root):
                from PySide6.QtWidgets import QMessageBox as _MB
                _MB.information(None, "EV AI", "EV AI is installing an update. It will open by itself in a moment.")
                return 0
        except Exception as e:
            print(f"[EV AI] Update-in-progress check skipped: {e}")
    # Only one EV AI at a time: a second start just brings the running one to the front (core/single_instance.py).
    try:
        from PySide6.QtCore import QObject, Signal as _Signal
        from core import single_instance as _single

        class _ShowBus(QObject):
            show = _Signal()

        _bus = _ShowBus()

        def _bring_to_front() -> None:
            w = state.get("window")          # defined further down in main(); set before anything can call this
            if w is None:
                return
            try:
                if w.isMinimized():
                    w.showNormal()
                w.show()
                w.raise_()
                w.activateWindow()
            except Exception as ex:                  # noqa: BLE001
                print(f"[EV AI] bring to front: {ex}")

        _bus.show.connect(_bring_to_front)
        if not _single.acquire(lambda: _bus.show.emit(), background="--background" in sys.argv):
            print("[EV AI] EV AI is already running: showing that window instead")
            return 0
        app.aboutToQuit.connect(_single.release)
        app._ev_show_bus = _bus
    except Exception as e:                           # noqa: BLE001
        print(f"[EV AI] single-instance check skipped: {e}")
    # Give the app font a real point size: some widgets otherwise ask for a
    # size of -1, which Qt reports as "QFont::setPointSize: Point size <= 0".
    _font = app.font()
    if _font.pointSizeF() <= 0:
        _font.setPointSizeF(9.0)
        app.setFont(_font)
    _icon_path = Path(__file__).resolve().parent / "assets" / "icons" / "ev.ico"
    if _icon_path.exists():
        app.setWindowIcon(QIcon(str(_icon_path)))
    apply_theme(app, _user_prefs.get("theme"))

    # Kept alive via this dict (not a local that falls out of scope) so
    # the MainWindow instance isn't garbage-collected the moment
    # _launch_main_window() returns.
    state = {"window": None, "gate": None, "splash": None, "started": False, "account": None, "notes": []}

    def _launch_main_window() -> None:
        window = MainWindow()
        background = "--background" in sys.argv
        if background:
            window._tray.set_enabled(True)          # a hidden start needs the tray icon so you can open the window
        hidden_start = bool((_user_prefs.get("start_in_tray") or background) and window._tray.is_active())
        window.show()
        if hidden_start:
            window.hide()
            window._tray.notify_hidden()
        state["window"] = window
        if hidden_start:
            print("[EV AI] Starting hidden in the tray")
        else:
            window.setWindowOpacity(max(0.6, min(1.0, int(_user_prefs.get("window_opacity")) / 100.0)))
        if state["account"] is not None:            # EV greets the person who signed in (and passes on anything to read)
            try:
                from core import personalise
                window._append_conversation("EV", personalise.greeting(state["account"].first_name))
                for note in state["notes"][:3]:
                    window._append_conversation("EV", str(note))
            except Exception as e:
                print(f"[EV AI] Greeting skipped: {e}")

    def _deny_and_quit(reason: str) -> None:
        print(f"[EV AI] Startup blocked by face check: {reason}")
        app.quit()

    def _begin(account=None, notes=()) -> None:
        """Someone is signed in (or the sign-in was skipped): their theme, then the face check and the app itself."""
        if state["started"]:
            return
        state["started"] = True
        state["account"], state["notes"] = account, list(notes or [])
        if account is not None:
            apply_theme(app, _user_prefs.get("theme"))           # this person's theme, not the previous one's
            try:
                from core import account_flow
                flow = account_flow.current()
                if flow is not None:
                    app.aboutToQuit.connect(flow.on_exit)        # a sign-in that wasn't meant to be kept ends here
            except Exception as e:
                print(f"[EV AI] Sign-out hook skipped: {e}")
        splash = StartupScreen()
        state["splash"] = splash
        splash.start(on_ok=_launch_main_window, on_denied=_deny_and_quit)

    # Sign-in first (ui/onboarding.py): a remembered sign-in opens EV straight away, otherwise the sign-in window shows.
    # EV_AI_SKIP_LOGIN=1 or --skip-login starts without it: a way back in if the sign-in screens themselves ever break.
    if os.environ.get("EV_AI_SKIP_LOGIN") == "1" or "--skip-login" in sys.argv:
        print("[EV AI] Sign-in skipped (EV_AI_SKIP_LOGIN / --skip-login)")
        _begin()
    else:
        try:
            from ui.onboarding import run_gate
            state["gate"] = run_gate(_begin, app.quit)
        except Exception as e:
            import traceback
            traceback.print_exc()
            if not state["started"]:
                from PySide6.QtWidgets import QMessageBox as _MB
                _MB.critical(None, "EV AI", f"The sign-in screen couldn't open ({e}).\n\nEV AI will close so your data stays "
                                            "protected. Please report this. To open EV AI anyway, start it with --skip-login "
                                            "(anyone using this Windows account can do that).")
                app.quit()
                sys.exit(1)

    # Make Ctrl+C in the terminal close EV AI cleanly instead of hitting
    # mid-frame inside a Qt paint call (which used to leave a dangling
    # QPainter and spam "QBackingStore::endPaint()" warnings forever).
    # Qt's event loop is mostly C++, so Python only gets a chance to run
    # its signal handler between events — the idle QTimer below forces
    # that chance to come around regularly.
    def _handle_sigint(*_args):
        print("\n[EV AI] Shutting down (Ctrl+C)...")
        app.quit()

    signal.signal(signal.SIGINT, _handle_sigint)
    _sigint_pump = QTimer()
    _sigint_pump.timeout.connect(lambda: None)
    _sigint_pump.start(200)

    return app.exec()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as _e:
        _fatal_startup(_e)
        sys.exit(1)
