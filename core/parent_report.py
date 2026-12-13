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


def _range_text(period: str) -> str:
    today = datetime.now().date()
    days = {"today": 1, "yesterday": 1, "week": 7, "month": 30}.get(period, 1)
    end = today - timedelta(days=1) if period == "yesterday" else today
    start = end - timedelta(days=days - 1)
    f = lambda d: f"{d.day} {d.strftime('%b')}"
    return f(end) if days == 1 else f"{f(start)} to {f(end)}"


def _daily(period: str) -> list[dict]:
    """What was done on each day of the week or month report: apps and websites with times, so the report shows what happened and not only how long."""
    n = {"week": 7, "month": 30}.get(period)
    if not n:
        return []
    out = []
    for day, secs in app_usage.daily_totals(n):
        try:
            label = datetime.fromisoformat(day).strftime("%a %d %b")
        except ValueError:
            label = day
        d = app_usage.day_detail(day, 4 if n <= 7 else 3, 3 if n <= 7 else 2)
        out.append({"label": label, "total": app_usage.fmt_duration(secs),
                    "apps": [f"{a} {app_usage.fmt_duration(t)}" for a, t in d["apps"]],
                    "sites": [f"{h} {app_usage.fmt_duration(t)}" for h, t in d["sites"]], "active": secs > 0 or bool(d["sites"])})
    return out


def build_full(period: str = "week") -> tuple[str, str, str]:
    """(subject, plain-text body, HTML body) for `period` (today, yesterday, week, month)."""
    s = app_usage.get_usage_summary(period)
    label = _LABEL.get(period, period)
    when = _range_text(period)
    title = f"EV AI usage report for {label} ({when})"
    text = [title, ""]
    rows: list[tuple[str, list[str]]] = []
    daily_html: list[dict] = []
    if "error" in s or s.get("message"):
        text.append(s.get("error") or s.get("message"))
    else:
        text.append(f"Total time on this computer: {s['total']}")
        daily = _daily(period)
        if daily:
            text += ["", "What was done each day:"]
            for d in daily:
                if not d["active"]:
                    text.append(f"  {d['label']}: nothing recorded"); continue
                text.append(f"  {d['label']}: {d['total']}")
                if d["apps"]:
                    text.append("      apps: " + ", ".join(d["apps"]))
                if d["sites"]:
                    text.append("      websites: " + ", ".join(d["sites"]))
            daily_html = daily
        top = s.get("top_apps") or s.get("apps") or []
        if top:
            items = [f"{a.get('app', a.get('name', ''))}: {a.get('time', '')}" for a in top[:8]]
            text += ["", "Most used apps:"] + [f"  - {x}" for x in items]; rows.append(("Most used apps", items))
        if s.get("by_category"):
            items = [f"{c}: {t}" for c, t in s["by_category"].items()]
            text += ["", "By kind of use:"] + [f"  - {x}" for x in items]; rows.append(("By kind of use", items))
        if s.get("top_websites_in_chrome"):
            items = [f"{w['site']}: {w['time']}" for w in s["top_websites_in_chrome"]]
            text += ["", "Websites in Chrome:"] + [f"  - {x}" for x in items]; rows.append(("Websites in Chrome", items))
    foot = ("This report was sent from EV AI on the computer it describes, to the address set in its Insights window. "
            "It lists only app names, website names and times. It does not include what was typed, read or watched.")
    text += ["", foot]
    from html import escape as e
    h = [f'<div style="font-family:Segoe UI,Arial,sans-serif;max-width:560px;color:#1f2430">',
         f'<h2 style="margin:0 0 4px">EV AI usage report</h2><div style="color:#667;margin-bottom:14px">{e(label.capitalize())} ({e(when)})</div>']
    if "error" in s or s.get("message"):
        h.append(f"<p>{e(s.get('error') or s.get('message'))}</p>")
    else:
        h.append(f'<p style="font-size:18px;margin:0 0 12px"><b>Total time on this computer: {e(str(s["total"]))}</b></p>')
        if daily_html:
            h.append('<h3 style="margin:14px 0 4px;font-size:14px">What was done each day</h3>')
            for d in daily_html:
                if not d["active"]:
                    h.append(f'<p style="margin:6px 0;color:#889"><b>{e(d["label"])}</b>: nothing recorded</p>'); continue
                h.append(f'<p style="margin:8px 0 0"><b>{e(d["label"])}</b>: {e(d["total"])}</p>'
                         '<ul style="margin:2px 0 0;padding-left:18px">'
                         + (f'<li>Apps: {e(", ".join(d["apps"]))}</li>' if d["apps"] else "")
                         + (f'<li>Websites: {e(", ".join(d["sites"]))}</li>' if d["sites"] else "") + "</ul>")
        for head, items in rows:
            h.append(f'<h3 style="margin:14px 0 4px;font-size:14px">{e(head)}</h3><ul style="margin:0;padding-left:18px">'
                     + "".join(f"<li>{e(x)}</li>" for x in items) + "</ul>")
    h.append(f'<p style="color:#778;font-size:12px;margin-top:18px">{e(foot)}</p></div>')
    return f"EV AI usage report: {label} ({when})", "\n".join(text), "".join(h)


def build(period: str = "week") -> tuple[str, str]:
    """(subject, plain-text body) for `period`."""
    sub, text, _ = build_full(period)
    return sub, text


def send(period: str = "week") -> dict:
    to = (user_prefs.get("parent_email") or "").strip()
    if not valid(to):
        return {"error": "Type the parent's email address in Insights first."}
    subject, body, html = build_full(period)
    r = None
    from core import google_account as g
    if g.connected() and g.has_scope("gmail.send"):       # sent from the signed-in Google account, no password needed
        try:
            r = g.send_mail(to, subject, body, html)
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
