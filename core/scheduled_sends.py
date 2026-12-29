"""
core/scheduled_sends.py
------------------------
SEND LATER for email and WhatsApp. A message waits in data/scheduled_sends.json until its time, and EV sends it then.
EV has to be running at that time; if the PC was off, a late message is sent as soon as EV starts again.
"""
from __future__ import annotations

import json
import secrets
import threading
from datetime import datetime, timedelta

from config import APP_ROOT

_PATH = APP_ROOT / "data" / "scheduled_sends.json"
from core import userctx  # noqa: E402


def _p():
    """This person's copy of the file (a private folder for every account but the first)."""
    return userctx.resolve(_PATH)

_LOCK = threading.Lock()
KINDS = ("email", "whatsapp")


def _load() -> list[dict]:
    try:
        d = json.loads(_p().read_text(encoding="utf-8"))
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def _save(items: list[dict]) -> None:
    _p().parent.mkdir(parents=True, exist_ok=True)
    _p().write_text(json.dumps(items, indent=1, ensure_ascii=False), encoding="utf-8")


def parse_when(when: str = "", in_minutes: int = 0) -> datetime | None:
    """A local date and time such as 2026-12-06T09:00, or `in_minutes` from now."""
    if in_minutes:
        return datetime.now() + timedelta(minutes=max(1, min(int(in_minutes), 60 * 24 * 365)))
    try:
        t = datetime.fromisoformat((when or "").strip().replace(" ", "T", 1))
    except ValueError:
        return None
    return t.astimezone().replace(tzinfo=None) if t.tzinfo else t


def add(kind: str, to: str, body: str, subject: str = "", when: str = "", in_minutes: int = 0) -> dict:
    kind = (kind or "").lower()
    if kind not in KINDS:
        return {"error": "I can schedule an email or a WhatsApp message."}
    if not (to or "").strip() or not (body or "").strip():
        return {"error": "A scheduled message needs a recipient and a message."}
    t = parse_when(when, in_minutes)
    if t is None:
        return {"error": "I couldn't read that time. Use a form like 2026-12-06T09:00."}
    if t < datetime.now() - timedelta(minutes=1):
        return {"error": "That time has already passed."}
    item = {"id": secrets.token_hex(3), "kind": kind, "to": to.strip(), "subject": (subject or "").strip(),
            "body": body.strip(), "when": t.isoformat(timespec="minutes"), "status": "pending", "note": ""}
    with _LOCK:
        items = _load()
        items.append(item)
        _save(items)
    return {"status": "scheduled", **{k: item[k] for k in ("id", "kind", "to", "when")}}


def pending() -> list[dict]:
    return sorted((i for i in _load() if i.get("status") == "pending"), key=lambda i: i["when"])


def recent() -> list[dict]:
    """Everything, soonest first, for the SCHEDULED window (pending, then what was sent or failed)."""
    items = _load()
    return sorted(items, key=lambda i: (i.get("status") != "pending", i["when"]))


def cancel(item_id: str) -> bool:
    with _LOCK:
        items = _load()
        keep = [i for i in items if not (i["id"] == item_id and i.get("status") == "pending")]
        if len(keep) == len(items):
            return False
        _save(keep)
    return True


def clear_finished() -> None:
    with _LOCK:
        _save([i for i in _load() if i.get("status") == "pending"])


def run_due(now: datetime | None = None, send_email=None, send_whatsapp=None) -> list[dict]:
    """Sends every pending message whose time has come. Returns the items that were handled."""
    now = now or datetime.now()
    if send_email is None:
        from tools import mailer
        send_email = lambda i: mailer.send_email(i["to"], i["subject"] or "(no subject)", i["body"], confirmed=True)
    if send_whatsapp is None:
        from tools import whatsapp
        send_whatsapp = lambda i: whatsapp.send_whatsapp_message(i["to"], i["body"], confirmed=True)
    with _LOCK:
        items = _load()
        due = [i for i in items if i.get("status") == "pending" and datetime.fromisoformat(i["when"]) <= now]
        for i in due:
            i["status"] = "sending"        # so a second timer tick cannot send it twice
        if due:
            _save(items)
    done = []
    for i in due:
        try:
            r = (send_email if i["kind"] == "email" else send_whatsapp)(i)
        except Exception as e:
            r = {"error": str(e)}
        ok = "error" not in r and not r.get("confirmation_required")
        i["status"] = "sent" if ok else "failed"
        i["note"] = ("Sent." if ok else str(r.get("error") or "Not sent."))[:200]
        done.append(i)
    if done:
        with _LOCK:
            items = _load()
            by = {i["id"]: i for i in done}
            _save([by.get(i["id"], i) for i in items])
    return done


def describe(i: dict) -> str:
    when = datetime.fromisoformat(i["when"]).strftime("%a %d %b, %H:%M")
    tail = {"pending": "", "sent": "  (sent)", "failed": "  (FAILED: " + i.get("note", "") + ")", "sending": "  (sending)"}.get(i.get("status"), "")
    return f"{when}  -  {i['kind'].upper()} to {i['to']}: {i['body'][:50]}{tail}"
