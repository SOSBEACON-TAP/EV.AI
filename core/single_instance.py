"""
single_instance.py
------------------
Only one EV AI can run at a time (per Windows user). The first copy listens on a small port that only this computer can
reach. A second copy finds it, asks it to come to the front, and exits. Standard library only, so it can be tested anywhere.

A copy that is just closing answers "closing" instead of "ok", and a copy started by a restart (EV_AI_RESTARTING=1) waits
for the old one to go, so a restart never ends with nothing running.
"""
from __future__ import annotations

import getpass
import os
import socket
import sys
import threading
import time
import zlib
from typing import Callable

_server: socket.socket | None = None
_thread: threading.Thread | None = None
_stop = threading.Event()
_closing = False
_on_show: Callable[[], None] | None = None


def _port() -> int:
    try:
        who = getpass.getuser()
    except Exception:                                    # noqa: BLE001
        who = "user"
    return 47200 + zlib.crc32(("EV.AI.Assistant|" + who).encode("utf-8")) % 800


def _try_listen(port: int) -> socket.socket | None:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if sys.platform == "win32" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)     # no other program may share the port
        elif sys.platform != "win32":
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)            # a port left in TIME_WAIT by the last copy is fine
        s.bind(("127.0.0.1", port))
        s.listen(4)
        return s
    except OSError:
        s.close()
        return None


def _ask_running(port: int, message: bytes) -> str:
    """'ok' (an EV AI answered), 'closing' (one is closing), or '' (nobody, or not EV AI)."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1.0) as c:
            c.settimeout(1.5)
            c.sendall(message + b"\n")
            reply = c.recv(32).strip()
    except OSError:
        return ""
    return {b"EV-OK": "ok", b"EV-CLOSING": "closing"}.get(reply, "")


def _serve(srv: socket.socket, stop: threading.Event) -> None:
    srv.settimeout(0.2)                                   # wake up often, so release() can stop this quickly and for good
    while not stop.is_set():
        try:
            conn, _ = srv.accept()
        except socket.timeout:
            continue
        except OSError:
            return                                        # the listener was closed
        try:
            conn.settimeout(1.0)
            msg = conn.recv(32).strip()
            if _closing:
                conn.sendall(b"EV-CLOSING")
            else:
                conn.sendall(b"EV-OK")
                if msg == b"show" and _on_show is not None:
                    try:
                        _on_show()
                    except Exception as e:                # noqa: BLE001
                        print(f"[EV AI] single instance: show failed: {e}")
        except OSError:
            pass
        finally:
            try:
                conn.close()
            except OSError:
                pass


def acquire(on_show: Callable[[], None], background: bool = False, wait: float = 8.0, port: int | None = None) -> bool:
    """True: this copy is the only one (keep starting). False: another copy is running and was told to show itself."""
    global _server, _thread, _stop, _on_show, _closing
    port = port or _port()
    restarting = os.environ.get("EV_AI_RESTARTING") == "1"
    deadline = time.monotonic() + (20.0 if restarting else wait)
    while True:
        srv = _try_listen(port)
        if srv is not None:
            _server, _on_show, _closing = srv, on_show, False
            _stop = threading.Event()
            _thread = threading.Thread(target=_serve, args=(srv, _stop), daemon=True, name="ev-single-instance")
            _thread.start()
            return True
        answer = _ask_running(port, b"bg" if background else b"show")
        if answer == "ok" and not restarting:
            return False
        if answer == "":
            return True                                   # the port is taken by something else: never stop EV AI for that
        if time.monotonic() > deadline:
            return answer != "ok"                        # still held by a running copy: leave it; a stuck closing copy: go on
        time.sleep(0.3)                                   # an old copy is closing (or a restart is waiting for it)


def release() -> None:
    """Call when this copy is closing: a new copy may then take over at once."""
    global _server, _thread, _closing
    _closing = True
    _stop.set()
    if _thread is not None:
        _thread.join(timeout=1.5)
        _thread = None
    if _server is not None:
        try:
            _server.close()
        except OSError:
            pass
        _server = None
