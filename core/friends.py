"""
core/friends.py
-----------------
FRIENDS: other people who use EV AI. Send a friend request with their friend code, and once they accept you can text them and
call them from EV.

How it works (no EV server is needed): messages travel through the same free ntfy relay EV already uses for the phone.
  * Everyone has a public FRIEND CODE (EVF-XXXXX-XXXXX-C). Anyone who has your code can send you a friend request; nothing else.
    You must accept it, and you can block a person (their later requests are ignored).
  * Accepting swaps public keys (X25519). From then on, both sides derive the same secret key and a private channel name from it.
    Every text and call invitation is encrypted with that key (AES-GCM), so the relay only sees scrambled bytes.
  * A SAFETY CODE (six digits, the same on both PCs) lets you check by voice that nobody swapped the keys in the middle.
  * A call is a private meeting-room link on a video-call service (Jitsi Meet by default; change it in `call_service`). EV rings your
    friend, and when they press ANSWER, both of you open the room in your browser.
The relay keeps messages for about 12 hours, so a friend who was offline still gets them.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from config import APP_ROOT

_STORE = APP_ROOT / "data" / "friends.json"
_ALPHA = "0123456789abcdefghijklmnopqrstuvwxyz"
_ID_RE = re.compile(r"^[0-9a-z]{10}$")
_ROOM_RE = re.compile(r"^evcall-[0-9a-f]{16}$")
MAX_FRIENDS = 60
MAX_TEXT = 1000
DEFAULT_CALL_SERVICE = "https://meet.jit.si"


class FriendError(Exception):
    pass


def _check(body: str) -> str:
    return _ALPHA[sum((i + 1) * _ALPHA.index(c) for i, c in enumerate(body)) % 36]


def make_code(fid: str) -> str:
    c = fid.upper() + _check(fid).upper()
    return f"EVF-{c[:5]}-{c[5:10]}-{c[10]}"


def decode_code(code: str) -> str | None:
    c = "".join(ch for ch in (code or "").lower() if ch.isalnum())
    if c.startswith("evf"):
        c = c[3:]
    if len(c) != 11 or any(ch not in _ALPHA for ch in c):
        return None
    return c[:10] if _check(c[:10]) == c[10] else None


def _clean_name(name: str) -> str:
    return " ".join(re.sub(r"[^\w .'\-]", "", str(name or ""), flags=re.UNICODE).split())[:30] or "A friend"


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def inbox_topic(fid: str) -> str:
    return "evf-in-" + fid


# --------------------------------------------------------------------------- transport
class NtfyTransport:
    def __init__(self, server_fn):
        self._server = server_fn

    def post(self, topic: str, text: str) -> None:
        req = urllib.request.Request(f"{self._server()}/{topic}", data=text.encode(), method="POST")
        req.add_header("Cache", "yes")
        urllib.request.urlopen(req, timeout=8).close()

    def fetch(self, topics: list[str], since: str) -> list[dict]:
        url = f"{self._server()}/{','.join(topics)}/json?poll=1&since={urllib.parse.quote(since)}"
        out = []
        with urllib.request.urlopen(url, timeout=12) as r:
            for line in r:
                try:
                    ev = json.loads(line.decode("utf-8", "ignore"))
                except ValueError:
                    continue
                if ev.get("event") == "message":
                    out.append(ev)
        return out


# --------------------------------------------------------------------------- the address book
class Friends:
    def __init__(self, store=None, transport=None, clock=time.time, call_service=lambda: DEFAULT_CALL_SERVICE):
        from core import userctx
        self.store = store if store is not None else userctx.resolve(_STORE)
        self.net = transport
        self.clock = clock
        self.call_service = call_service
        self.lock = threading.RLock()
        self.d = self._load()

    # ---- storage
    def _load(self) -> dict:
        try:
            d = json.loads(self.store.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                d.setdefault("friends", {}); d.setdefault("seen", []); d.setdefault("history", {}); d.setdefault("since", "")
                d.setdefault("req_times", [])
                return d
        except (OSError, ValueError):
            pass
        return {"me": None, "friends": {}, "seen": [], "history": {}, "since": "", "req_times": []}

    def _save(self) -> None:
        self.store.parent.mkdir(parents=True, exist_ok=True)
        self.store.write_text(json.dumps(self.d, indent=1), encoding="utf-8")

    # ---- identity
    @property
    def has_identity(self) -> bool:
        return bool(self.d.get("me"))

    def ensure_identity(self, name: str = "") -> dict:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
        with self.lock:
            if not self.d.get("me"):
                priv = X25519PrivateKey.generate()
                raw_priv = priv.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
                raw_pub = priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
                self.d["me"] = {"id": "".join(secrets.choice(_ALPHA) for _ in range(10)), "name": _clean_name(name),
                                "priv": _b64(raw_priv), "pub": _b64(raw_pub)}
                self.d["since"] = str(int(self.clock()) - 30)
            elif name:
                self.d["me"]["name"] = _clean_name(name)
            self._save()
            return self.d["me"]

    def my_code(self) -> str:
        return make_code(self.ensure_identity()["id"])

    def my_name(self) -> str:
        return (self.d.get("me") or {}).get("name", "")

    def _shared_key(self, their_pub: str) -> bytes:
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
        from cryptography.hazmat.primitives.kdf.hkdf import HKDF
        me = X25519PrivateKey.from_private_bytes(_unb64(self.d["me"]["priv"]))
        secret = me.exchange(X25519PublicKey.from_public_bytes(_unb64(their_pub)))
        return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"ev-friends-v1").derive(secret)

    @staticmethod
    def _topic(key: bytes) -> str:
        return "evfc-" + hashlib.sha256(key + b"topic").hexdigest()[:24]

    def _seal(self, key: bytes, obj: dict) -> str:
        from core.compute import _aes
        nonce = secrets.token_bytes(12)
        return _b64(nonce + _aes()(key).encrypt(nonce, json.dumps(obj, separators=(",", ":")).encode(), b"ev-friends"))

    @staticmethod
    def _open(key: bytes, text: str) -> dict | None:
        from core.compute import _aes
        try:
            raw = _unb64(text.strip())
            obj = json.loads(_aes()(key).decrypt(raw[:12], raw[12:], b"ev-friends"))
            return obj if isinstance(obj, dict) else None
        except Exception:
            return None

    # ---- read-only views
    def friends(self) -> list[dict]:
        out = []
        for fid, f in self.d["friends"].items():
            out.append({"id": fid, "name": f.get("name", "A friend"), "state": f["state"]})
        return sorted(out, key=lambda x: x["name"].lower())

    def find(self, who: str) -> str | None:
        """The id of the accepted friend called `who` (exact name first, then a unique 'contains')."""
        w = (who or "").strip().lower()
        ok = [(fid, f) for fid, f in self.d["friends"].items() if f["state"] == "friend"]
        for fid, f in ok:
            if f["name"].lower() == w:
                return fid
        part = [fid for fid, f in ok if w and w in f["name"].lower()]
        return part[0] if len(part) == 1 else None

    def safety_code(self, fid: str) -> str:
        f = self.d["friends"].get(fid)
        if not f or not f.get("key"):
            return ""
        n = int.from_bytes(hashlib.sha256(_unb64(f["key"]) + b"safety").digest()[:4], "big") % 1_000_000
        return f"{n:06d}"[:3] + " " + f"{n:06d}"[3:]

    def history(self, fid: str) -> list[dict]:
        return list(self.d["history"].get(fid, []))

    # ---- actions
    def _post_inbox(self, fid: str, obj: dict) -> None:
        if self.net is None:
            raise FriendError("No connection to the relay.")
        self.net.post(inbox_topic(fid), json.dumps(obj, separators=(",", ":")))

    def send_request(self, code: str) -> dict:
        fid = decode_code(code)
        me = self.ensure_identity()
        if not fid:
            return {"error": "That friend code isn't valid. Check it and try again."}
        if fid == me["id"]:
            return {"error": "That is your own code."}
        with self.lock:
            cur = self.d["friends"].get(fid)
            if cur and cur["state"] == "friend":
                return {"error": f"{cur['name']} is already your friend."}
            if cur and cur["state"] == "blocked":
                return {"error": "You blocked this person. Unblock them first."}
            if len([1 for f in self.d["friends"].values() if f["state"] != "blocked"]) >= MAX_FRIENDS:
                return {"error": "Your friends list is full."}
            if not cur:
                self.d["friends"][fid] = {"name": "(waiting for them)", "state": "pending_out"}
            self._save()
        try:
            self._post_inbox(fid, {"t": "req", "id": me["id"], "name": me["name"] or "A friend", "pub": me["pub"]})
        except Exception as e:
            return {"error": f"Couldn't send the request: {e}"}
        return {"status": "requested"}

    def _befriend(self, fid: str, name: str, their_pub: str) -> None:
        key = self._shared_key(their_pub)
        self.d["friends"][fid] = {"name": _clean_name(name), "state": "friend", "pub": their_pub, "key": _b64(key), "topic": self._topic(key)}

    def accept(self, fid: str) -> dict:
        me = self.ensure_identity()
        with self.lock:
            f = self.d["friends"].get(fid)
            if not f or f["state"] != "pending_in":
                return {"error": "There is no request from that person."}
            self._befriend(fid, f["name"], f["pub"])
            self._save()
        try:
            self._post_inbox(fid, {"t": "acc", "id": me["id"], "name": me["name"] or "A friend", "pub": me["pub"]})
        except Exception as e:
            return {"error": f"Accepted, but couldn't tell them yet: {e}"}
        return {"status": "friends", "name": self.d["friends"][fid]["name"]}

    def decline(self, fid: str, block: bool = False) -> None:
        with self.lock:
            f = self.d["friends"].get(fid)
            if not f:
                return
            if block:
                self.d["friends"][fid] = {"name": f.get("name", "A friend"), "state": "blocked"}
            else:
                del self.d["friends"][fid]
            self._save()

    def unblock(self, fid: str) -> None:
        with self.lock:
            if self.d["friends"].get(fid, {}).get("state") == "blocked":
                del self.d["friends"][fid]
                self._save()

    def remove(self, fid: str) -> None:
        with self.lock:
            self.d["friends"].pop(fid, None)
            self.d["history"].pop(fid, None)
            self._save()

    def _conv(self, fid: str):
        f = self.d["friends"].get(fid)
        if not f or f["state"] != "friend":
            raise FriendError("That person is not your friend yet.")
        return f, _unb64(f["key"])

    def send_text(self, fid: str, text: str) -> dict:
        text = (text or "").strip()[:MAX_TEXT]
        if not text:
            return {"error": "Write something first."}
        try:
            f, key = self._conv(fid)
            self.net.post(f["topic"], self._seal(key, {"t": "msg", "from": self.d["me"]["id"], "text": text}))
        except FriendError as e:
            return {"error": str(e)}
        except Exception as e:
            return {"error": f"Couldn't send: {e}"}
        self._remember(fid, "me", text)
        return {"status": "sent", "to": f["name"]}

    def send_game(self, fid: str, msg: dict) -> dict:
        """Sends one move of a friend game (see core/minigames.py). Only well-formed game messages go out."""
        from core import minigames
        clean = minigames.clean_game_message(msg)
        if clean is None:
            return {"error": "That is not a game move."}
        try:
            f, key = self._conv(fid)
            self.net.post(f["topic"], self._seal(key, {"t": "game", "from": self.d["me"]["id"], **clean}))
        except FriendError as e:
            return {"error": str(e)}
        except Exception as e:
            return {"error": f"Couldn't send: {e}"}
        return {"status": "sent", "to": f["name"]}

    def start_call(self, fid: str) -> dict:
        try:
            f, key = self._conv(fid)
            room = "evcall-" + secrets.token_hex(8)
            self.net.post(f["topic"], self._seal(key, {"t": "call", "from": self.d["me"]["id"], "name": self.d["me"]["name"], "room": room}))
        except FriendError as e:
            return {"error": str(e)}
        except Exception as e:
            return {"error": f"Couldn't ring them: {e}"}
        return {"status": "ringing", "name": f["name"], "room": room, "url": self.room_url(room)}

    def room_url(self, room: str) -> str:
        if not _ROOM_RE.match(room or ""):
            raise FriendError("Bad room name.")
        return self.call_service().rstrip("/") + "/" + room

    def decline_call(self, fid: str, room: str) -> None:
        try:
            f, key = self._conv(fid)
            self.net.post(f["topic"], self._seal(key, {"t": "decline", "from": self.d["me"]["id"], "room": room}))
        except Exception:
            pass

    def _remember(self, fid: str, who: str, text: str) -> None:
        with self.lock:
            h = self.d["history"].setdefault(fid, [])
            h.append({"who": who, "text": text, "ts": int(self.clock())})
            del h[:-200]
            self._save()

    # ---- receiving
    def poll(self) -> list[dict]:
        """Fetches new messages and returns events: request, friend, message, call, declined."""
        if not self.has_identity or self.net is None:
            return []
        with self.lock:
            me = self.d["me"]
            topics = [inbox_topic(me["id"])] + [f["topic"] for f in self.d["friends"].values() if f["state"] == "friend"]
            since = self.d.get("since") or str(int(self.clock()) - 30)
        raw = self.net.fetch(topics, since)
        events = []
        with self.lock:
            for ev in sorted(raw, key=lambda e: e.get("time", 0)):
                mid = ev.get("id", "")
                if mid in self.d["seen"]:
                    continue
                self.d["seen"] = (self.d["seen"] + [mid])[-400:]
                self.d["since"] = mid or self.d["since"]
                msg = str(ev.get("message", ""))
                if len(msg) > 8000:
                    continue
                if ev.get("topic") == inbox_topic(me["id"]):
                    e = self._on_inbox(msg)
                else:
                    e = self._on_conv(ev.get("topic", ""), msg, ev.get("time", self.clock()))
                if e:
                    events.append(e)
            self._save()
        return events

    def _on_inbox(self, msg: str) -> dict | None:
        try:
            o = json.loads(msg)
            fid, name, pub, t = o["id"], _clean_name(o["name"]), o["pub"], o["t"]
            if not isinstance(fid, str) or not _ID_RE.match(fid) or len(_unb64(pub)) != 32 or t not in ("req", "acc"):
                return None
        except Exception:
            return None
        if fid == self.d["me"]["id"]:
            return None
        cur = self.d["friends"].get(fid)
        if cur and cur["state"] == "blocked":
            return None
        if t == "req":
            if cur and cur["state"] == "friend":
                return None
            if cur and cur["state"] == "pending_out":          # we both asked: that is a yes
                self._befriend(fid, name, pub)
                try:
                    me = self.d["me"]
                    self._post_inbox(fid, {"t": "acc", "id": me["id"], "name": me["name"] or "A friend", "pub": me["pub"]})
                except Exception:
                    pass
                return {"type": "friend", "fid": fid, "name": name}
            now = self.clock()
            self.d["req_times"] = [x for x in self.d["req_times"] if now - x < 3600]
            if len(self.d["req_times"]) >= 5 or len(self.d["friends"]) >= MAX_FRIENDS:    # spam guard
                return None
            self.d["req_times"].append(now)
            self.d["friends"][fid] = {"name": name, "state": "pending_in", "pub": pub}
            return {"type": "request", "fid": fid, "name": name}
        if cur and cur["state"] == "pending_out":
            self._befriend(fid, name, pub)
            return {"type": "friend", "fid": fid, "name": name}
        return None

    def _on_conv(self, topic: str, msg: str, ev_time) -> dict | None:
        for fid, f in self.d["friends"].items():
            if f["state"] == "friend" and f.get("topic") == topic:
                o = self._open(_unb64(f["key"]), msg)
                if not o or o.get("from") == self.d["me"]["id"]:
                    return None
                t = o.get("t")
                if t == "msg" and isinstance(o.get("text"), str):
                    text = o["text"][:MAX_TEXT]
                    h = self.d["history"].setdefault(fid, [])
                    h.append({"who": "them", "text": text, "ts": int(ev_time)})
                    del h[:-200]
                    return {"type": "message", "fid": fid, "name": f["name"], "text": text}
                if t == "call" and _ROOM_RE.match(str(o.get("room", ""))) and self.clock() - float(ev_time) < 60:
                    return {"type": "call", "fid": fid, "name": f["name"], "room": o["room"]}
                if t == "game" and self.clock() - float(ev_time) < 300:
                    from core import minigames
                    g = minigames.clean_game_message(o)
                    if g is not None:
                        return {"type": "game", "fid": fid, "name": f["name"], "game": g}
                    return None
                if t == "decline" and _ROOM_RE.match(str(o.get("room", ""))):
                    return {"type": "declined", "fid": fid, "name": f["name"], "room": o["room"]}
                return None
        return None


# --------------------------------------------------------------------------- shared instance
_instance: Friends | None = None


def reset() -> None:
    """Forgets the shared object (its list of friends is kept per person), so the next get() starts from the signed-in one."""
    global _instance
    _instance = None


try:
    from core import userctx as _userctx
    _userctx.on_change(reset)
except Exception:                                  # noqa: BLE001
    pass


def get() -> Friends:
    global _instance
    if _instance is None:
        from core import devices, user_prefs
        _instance = Friends(transport=NtfyTransport(devices.server),
                            call_service=lambda: user_prefs.get("call_service") or DEFAULT_CALL_SERVICE)
    return _instance
