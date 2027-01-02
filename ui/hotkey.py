"""
ui/hotkey.py
--------------
Global hotkey (Windows): Ctrl+Alt+E shows/hides EV from anywhere, even when
another app has focus. Uses the Win32 RegisterHotKey call plus a Qt native
event filter — no extra packages. If another program already owns the
combination, registration quietly fails and EV simply has no hotkey.
"""

import sys

from PySide6.QtCore import QAbstractNativeEventFilter, QTimer
from PySide6.QtWidgets import QApplication

_MOD_ALT, _MOD_CONTROL, _MOD_NOREPEAT = 0x0001, 0x0002, 0x4000
_VK_E = 0x45
_WM_HOTKEY = 0x0312
_HOTKEY_ID = 0x4556   # "EV"

LABEL = "Ctrl+Alt+E"


class GlobalHotkey(QAbstractNativeEventFilter):
    def __init__(self, callback, hotkey_id: int = _HOTKEY_ID, vk: int = _VK_E, modifiers: int = _MOD_CONTROL | _MOD_ALT):
        super().__init__()
        self._callback = callback
        self._registered = False
        self._id = hotkey_id
        self._vk = vk
        self._mods = modifiers
        self._want = False          # wanted on: keep trying while another copy (for example the one being restarted) still holds the key

    def enable(self) -> bool:
        if sys.platform != "win32" or self._registered:
            return self._registered
        try:
            import ctypes
            ok = ctypes.windll.user32.RegisterHotKey(
                None, self._id, self._mods | _MOD_NOREPEAT, self._vk)
        except Exception:
            ok = False
        if ok:
            QApplication.instance().installNativeEventFilter(self)
            self._registered = True
        return self._registered

    def enable_retry(self, tries: int = 40, every_ms: int = 1500) -> None:
        """Turn the hotkey on; when Windows says it is taken (often the old copy of EV during a restart or update that has not
        quite exited yet) try again every 1.5 s for a minute instead of giving up for good."""
        self._want = True
        if self.enable() or tries <= 0:
            return
        QTimer.singleShot(every_ms, lambda: self._want and self.enable_retry(tries - 1, every_ms))

    def disable(self) -> None:
        self._want = False
        if not self._registered:
            return
        try:
            import ctypes
            ctypes.windll.user32.UnregisterHotKey(None, self._id)
            QApplication.instance().removeNativeEventFilter(self)
        except Exception:
            pass
        self._registered = False

    def nativeEventFilter(self, event_type, message):
        if self._registered and bytes(event_type) == b"windows_generic_MSG":
            try:
                import ctypes
                from ctypes import wintypes
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == _WM_HOTKEY and msg.wParam == self._id:
                    self._callback()
                    return True, 0
            except Exception:
                pass
        return False, 0
