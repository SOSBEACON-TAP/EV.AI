"""
core/secure_blob.py
-------------------
Locks a small piece of data (the "stay signed in" token) so only this Windows user on this PC can read it back:
Windows' own data-protection API (DPAPI), the same thing browsers use for saved passwords. The key never leaves
Windows and isn't in any file we write.

protect() / unprotect() return None when protection isn't possible. Callers then simply don't remember the
sign-in; they never fall back to writing the secret in the clear on Windows.
On other systems (only used when developing) the data is kept in a file only the owner can read.

Standard library only.
"""
from __future__ import annotations

import sys

_ENTROPY = b"EV AI stay-signed-in v1"
_PLAIN = b"PLAIN1:"


def _win_protect(data: bytes, decrypt: bool) -> bytes | None:
    import ctypes
    from ctypes import wintypes

    class _Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    def make(raw: bytes):
        buf = ctypes.create_string_buffer(raw, len(raw))
        return _Blob(len(raw), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf

    crypt32, kernel32 = ctypes.windll.crypt32, ctypes.windll.kernel32
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    inb, keep1 = make(data)
    ent, keep2 = make(_ENTROPY)
    out = _Blob()
    if decrypt:
        ok = crypt32.CryptUnprotectData(ctypes.byref(inb), None, ctypes.byref(ent), None, None, 0, ctypes.byref(out))
    else:
        ok = crypt32.CryptProtectData(ctypes.byref(inb), "EV AI", ctypes.byref(ent), None, None, 0, ctypes.byref(out))
    if not ok:
        return None
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(out.pbData, ctypes.c_void_p))


def protect(data: bytes) -> bytes | None:
    try:
        if sys.platform == "win32":
            return _win_protect(data, False)
        return _PLAIN + data
    except Exception:                                          # noqa: BLE001 - never let this break sign-in
        return None


def unprotect(blob: bytes) -> bytes | None:
    try:
        if sys.platform == "win32":
            if blob.startswith(_PLAIN):
                return None                                    # a clear-text blob is never trusted on Windows
            return _win_protect(blob, True)
        return blob[len(_PLAIN):] if blob.startswith(_PLAIN) else None
    except Exception:                                          # noqa: BLE001
        return None
