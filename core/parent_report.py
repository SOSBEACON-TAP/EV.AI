"""
core/parent_report.py
-----------------------
Send your own usage report (apps, categories, websites) to a parent or guardian by email.

It is always your choice and always visible: the address is typed into Insights by whoever uses this computer, the report goes out only when
you press SEND REPORT NOW or when you switch on the weekly option (the switch and the date of the last report are shown in Insights),
and the email says it was sent from EV AI. Nothing is sent about anything that is not already in Insights.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

from core import app_usage, user_prefs

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_LABEL = {"today": "today", "yesterday": "yesterday", "week": "the last 7 days", "month": "the last 30 days"}


def valid(address: str) -> bool:
    return bool(_EMAIL.match((address or "").strip()))


def build(period: str = "week") -> tuple[str, str]:
    """(subject, plain-text body) for `period` (today, yesterday, week, month)."""
    s = app_usage.get_usage_summary(period)
    label = _LABEL.get(period, period)
    lines = [f"EV AI usage report for {label}", ""]
    if "error" in s or s.get("message"):
        lines.append(s.get("error") or s.get("message"))
    else:
        lines.append(f"Total time on this computer: {s['total']}")
        top = s.get("top_apps") or s.get("apps") or []
        if top:
            lines += ["", "Most used apps:"] + [f"  - {a.get('app', a.get('name', ''))}: {a.get('time', '')}" for a in top[:8]]
        if s.get("by_category"):
            lines += ["", "By kind of use:"] + [f"  - {c}: {t}" for c, t in s["by_category"].items()]
        if s.get("top_websites_in_chrome"):
            lines += ["", "Websites in Chrome:"] + [f"  - {w['site']}: {w['time']}" for w in s["top_websites_in_chrome"]]
    lines += ["", "This report was sent from EV AI on the computer it describes, to the address set in its Insights window.",
              "It lists only app names, website names and times. It does not include what was typed, read or watched."]
    return f"EV AI usage report: {label}", "\n".join(lines)


def send(period: str = "week") -> dict:
    to = (user_prefs.get("parent_email") or "").strip()
    if not valid(to):
        return {"error": "Type the parent's email address in Insights first."}
    subject, body = build(period)
    r = None
    from core import google_account as g
    if g.connected() and g.has_scope("gmail.send"):       # sent from the signed-in Google account, no password needed
        try:
            r = g.send_mail(to, subject, body)
        except g.GoogleError as e:
            r = {"error": str(e)}
    if r is None or "error" in r:
        from tools import mailer
        r2 = mailer.send_email(to, subject, body, confirmed=True)
        r = r2 if r is None or "error" not in r2 else r        # fall back to the email account in Settings
    r = dict(r)
    if "error" not in r:
        user_prefs.set_value("parent_email", to)                       # remembered for next time
        user_prefs.set_value("parent_report_last", datetime.now().isoformat(timespec="minutes"))
        user_prefs.set_value("parent_report_weekly", True)             # after the first report, one goes out every week
    return r


def due(now: datetime | None = None) -> bool:
    """True when the weekly report is on, an address is set, you have sent a first report yourself, and a week has passed since the last one."""
    if not user_prefs.get("parent_report_weekly") or not valid(user_prefs.get("parent_email")):
        return False
    last = user_prefs.get("parent_report_last")
    try:
        return (now or datetime.now()) - datetime.fromisoformat(last) >= timedelta(days=7)
    except ValueError:
        return False          # nothing goes out by itself until you have pressed SEND REPORT NOW once


def send_if_due() -> dict | None:
    return send("week") if due() else None
