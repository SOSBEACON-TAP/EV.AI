"""Share a short usage summary (app names and times only) between this computer and the connected phone.

Each device posts an encrypted message to its own private channel on the same relay used for device pairing
and reads the other device's channel. The key comes from the pairing code, so only the two paired devices can
read it. Nothing is sent unless a device is connected."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import time
import urllib.request
from datetime import date

from core import app_usage, devices

_AAD = b"ev-usage"
_DAYS = 7
_TOP = 5


def key_for(device_id: str) -> bytes:
    return hashlib.sha256(("ev-usage|" + device_id).encode()).digest()


def topic(device_id: str, who: str) -> str:
    return f"{devices.topic_for(device_id)}-usage-{who}"


def seal(device_id: str, obj: dict) -> str:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    nonce = os.urandom(12)
    ct = AESGCM(key_for(device_id)).encrypt(nonce, json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode(), _AAD)
    return base64.b64encode(nonce + ct).decode()


def unseal(device_id: str, text: str) -> dict | None:
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        raw = base64.b64decode(text.strip())
        obj = json.loads(AESGCM(key_for(device_id)).decrypt(raw[:12], raw[12:], _AAD))
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def build_payload() -> dict:
    from core import parent_report, shorts
    days = []
    for iso, _total in app_usage.daily_totals(_DAYS):
        det = app_usage.day_detail(iso, max_apps=12, max_sites=0)
        apps, total = [], 0
        for name, secs in det["apps"]:
            nm = parent_report.app_name(name)
            if nm:
                total += int(secs)
                if len(apps) < _TOP:
                    apps.append([nm[:24], int(secs)])
        sh, _vd = shorts.day_counts(iso)
        days.append({"d": iso, "t": total, "a": apps, "s": sh, "sw": shorts.day_watched(iso)})
    return {"v": 1, "from": "pc", "ts": int(time.time()), "days": days}


def push(payload: dict | None = None) -> tuple[bool, str]:
    did = devices.connected_id()
    if not did:
        return False, "No device is connected."
    body = seal(did, payload or build_payload()).encode()
    req = urllib.request.Request(f"{devices.server()}/{topic(did, 'pc')}", data=body, method="POST")
    req.add_header("Content-Type", "text/plain")
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            return 200 <= r.status < 300, "sent"
    except Exception as e:
        return False, str(e)


def pull(timeout: float = 8.0) -> dict | None:
    """The phone's latest summary (last 12 hours), or None."""
    did = devices.connected_id()
    if not did:
        return None
    try:
        with urllib.request.urlopen(f"{devices.server()}/{topic(did, 'phone')}/json?poll=1&since=12h", timeout=timeout) as r:
            lines = r.read().decode("utf-8", "ignore").splitlines()
    except Exception:
        return None
    for line in reversed(lines):
        try:
            ev = json.loads(line)
        except Exception:
            continue
        if ev.get("event") == "message":
            obj = unseal(did, ev.get("message", ""))
            if obj and obj.get("from") == "phone":
                return obj
    return None


def sync_now() -> dict | None:
    """Post this computer's summary, then return the phone's."""
    if not devices.connected_id():
        return None
    push()
    return pull()
