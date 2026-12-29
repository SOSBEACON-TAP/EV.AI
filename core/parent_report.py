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

from core import app_usage, shorts, user_prefs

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


# Website and app names are written the way people say them, never as web addresses: mail apps turn anything that looks like an
# address (docs.google.com) into a blue link, and the report should read as plain words.
_SITES = {"youtube.com": "YouTube", "web.whatsapp.com": "WhatsApp Web", "whatsapp.com": "WhatsApp", "meet.google.com": "Google Meet",
          "docs.google.com": "Google Docs", "drive.google.com": "Google Drive", "sheets.google.com": "Google Sheets", "slides.google.com": "Google Slides",
          "calendar.google.com": "Google Calendar", "mail.google.com": "Gmail", "google.com": "Google",
          "classroom.google.com": "Google Classroom", "instagram.com": "Instagram", "facebook.com": "Facebook", "x.com": "X",
          "twitter.com": "X", "reddit.com": "Reddit", "wikipedia.org": "Wikipedia", "en.wikipedia.org": "Wikipedia",
          "github.com": "GitHub", "chatgpt.com": "ChatGPT", "claude.ai": "Claude", "netflix.com": "Netflix",
          "open.spotify.com": "Spotify Web", "amazon.in": "Amazon", "amazon.com": "Amazon", "linkedin.com": "LinkedIn",
          "discord.com": "Discord", "zoom.us": "Zoom", "teams.microsoft.com": "Microsoft Teams", "stackoverflow.com": "Stack Overflow"}
_TLDS = {"com", "org", "net", "in", "co", "io", "ai", "us", "uk", "edu", "gov", "app", "dev", "tv", "me", "info", "tech"}
_SYSTEM_APPS = {"searchhost", "applicationframehost", "shellexperiencehost", "startmenuexperiencehost", "textinputhost", "lockapp",
                "systemsettings", "runtimebroker", "taskhostw", "dwm", "explorer.exe_"}
_APP_NAMES = {"gethelp": "Get Help", "snippingtool": "Snipping Tool", "msedge": "Microsoft Edge", "wincompose": "WinCompose"}


def site_name(host: str) -> str:
    """'web.whatsapp.com' -> 'WhatsApp Web'; unknown hosts lose the address dots: 'news.example.com' -> 'news example'."""
    h = (host or "").strip().lower()
    h = h[4:] if h.startswith("www.") else h
    if h in _SITES:
        return _SITES[h]
    parts = h.split(".")
    while len(parts) > 1 and parts[-1] in _TLDS:
        parts.pop()
    if len(parts) > 1 and parts[-1] in {"co", "ac", "gov"}:
        parts.pop()
    return " ".join(parts).title() or h


def app_name(name: str) -> str | None:
    """A readable app name, or None for Windows plumbing that is not something the person used."""
    n = (name or "").strip()
    low = n.lower().replace(" ", "")
    if not n or low in _SYSTEM_APPS:
        return None
    return _APP_NAMES.get(low, n)


def _apps(pairs) -> list[str]:
    out = []
    for a, t in pairs:
        nm = app_name(a)
        if nm:
            out.append(f"{nm} {app_usage.fmt_duration(t)}")
    return out


def _period_days(period: str) -> list[str]:
    today = datetime.now().date()
    n = {"today": 1, "yesterday": 1, "week": 7, "month": 30}.get(period, 1)
    end = today - timedelta(days=1) if period == "yesterday" else today
    return [(end - timedelta(days=i)).isoformat() for i in range(n)]


def _count_words(sh: int, vd: int, wt: int = 0) -> str:
    return (f"{sh} short{'s' if sh != 1 else ''} scrolled, {wt} short{'s' if wt != 1 else ''} watched, "
            f"{vd} video{'s' if vd != 1 else ''} watched")


def phone_shorts_from(days: list, period: str) -> dict | None:
    """Shorts scrolled and watched on the phone for `period`, from the per-day numbers the phone sent (its last 7 days)."""
    if not days:
        return None
    wanted = set(_period_days(period))
    use = [d for d in days if isinstance(d, dict) and d.get("d") in wanted]
    if not use:
        return {"scrolled": 0, "watched": 0, "days": 0, "partial": period == "month"}
    return {"scrolled": sum(int(d.get("s") or 0) for d in use), "watched": sum(int(d.get("sw") or 0) for d in use),
            "days": len(use), "partial": period == "month"}


def phone_words(ph: dict) -> str:
    s, w = ph["scrolled"], ph["watched"]
    return (f"{s} short{'s' if s != 1 else ''} scrolled, {w} short{'s' if w != 1 else ''} watched"
            + (" (the phone sends its last 7 days)" if ph.get("partial") else ""))


def phone_shorts(period: str) -> dict | None:
    """The connected phone's shorts for `period` (asks the phone; falls back to the last answer). None when no phone is connected."""
    try:
        import json
        from core import devices, usage_sync
        if not devices.connected_id():
            return None
        from core import userctx
        cache = userctx.resolve(shorts._path().with_name("phone_shorts.json"))
        obj = usage_sync.pull(timeout=6)
        days = [{"d": d.get("d"), "s": d.get("s", 0), "sw": d.get("sw", 0)} for d in (obj or {}).get("days") or []]
        if days:
            try:
                cache.write_text(json.dumps(days), encoding="utf-8")
            except OSError:
                pass
        else:
            try:
                days = json.loads(cache.read_text(encoding="utf-8"))
            except Exception:
                days = []
        return phone_shorts_from(days, period)
    except Exception:
        return None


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
        d = app_usage.day_detail(day, 6 if n <= 7 else 4, 4 if n <= 7 else 3)
        sh, vd = shorts.day_counts(day)
        wt = shorts.day_watched(day)
        out.append({"shorts": sh, "watched": wt, "videos": vd, "label": label, "total": app_usage.fmt_duration(secs), "apps": _apps(d["apps"])[: 4 if n <= 7 else 3],
                    "sites": [f"{site_name(h)} {app_usage.fmt_duration(t)}" for h, t in d["sites"]], "active": secs > 0 or bool(d["sites"]) or bool(sh or vd or wt)})
    return out


def build_full(period: str = "week") -> tuple[str, str, str]:
    """(subject, plain-text body, HTML body) for `period` (today, yesterday, week, month). No web addresses anywhere, so nothing becomes a link."""
    s = app_usage.get_usage_summary(period)
    label = _LABEL.get(period, period)
    when = _range_text(period)
    text = [f"EV AI USAGE REPORT", f"{label.capitalize()} ({when})", ""]
    rows: list[tuple[str, list[str]]] = []
    daily_html: list[dict] = []
    sh, vd = shorts.range_counts(_period_days(period))
    wt = shorts.range_watched(_period_days(period))
    shorts_line = _count_words(sh, vd, wt)
    shorts_text = ["", "SHORTS AND VIDEOS", "-----------------",
                   f"  Laptop: {shorts_line} (YouTube Shorts, Instagram Reels, TikTok; a short counts as watched after {shorts.WATCH_SECONDS} seconds on screen; "
                   "YouTube videos watched 20 seconds or more; counted by the EV Chrome extension)"]
    rows.append(("Shorts and videos on the laptop", [shorts_line]))
    ph = phone_shorts(period)
    if ph:
        shorts_text.append(f"  Phone: {phone_words(ph)}")
        rows.append(("Shorts on the phone", [phone_words(ph)]))
    if "error" in s or s.get("message"):
        text.append(s.get("error") or s.get("message"))
    else:
        text += [f"TOTAL TIME ON THIS COMPUTER: {s['total']}"]
        daily = _daily(period)
        if daily:
            text += ["", "DAY BY DAY", "----------"]
            for d in daily:
                if not d["active"]:
                    text.append(f"{d['label']}: nothing recorded"); continue
                text.append(f"{d['label']}: {d['total']}")
                if d["shorts"] or d["videos"] or d["watched"]:
                    text.append("   Shorts and videos: " + _count_words(d["shorts"], d["videos"], d["watched"]))
                if d["apps"]:
                    text.append("   Apps: " + ", ".join(d["apps"]))
                if d["sites"]:
                    text.append("   Websites: " + ", ".join(d["sites"]))
            daily_html = daily
        top = s.get("top_apps") or s.get("apps") or []
        items = []
        for a in top:
            nm = app_name(a.get("app", a.get("name", "")))
            if nm:
                items.append(f"{nm}: {a.get('time', '')}")
        items = items[:6]
        if items:
            text += ["", "MOST USED APPS", "--------------"] + [f"  - {x}" for x in items]; rows.append(("Most used apps", items))
        if s.get("by_category"):
            items = [f"{c}: {t}" for c, t in s["by_category"].items()]
            text += ["", "BY KIND OF USE", "--------------"] + [f"  - {x}" for x in items]; rows.append(("By kind of use", items))
        if s.get("top_websites_in_chrome"):
            items = [f"{site_name(w['site'])}: {w['time']}" for w in s["top_websites_in_chrome"]]
            text += ["", "WEBSITES IN CHROME", "------------------"] + [f"  - {x}" for x in items]; rows.append(("Websites in Chrome", items))
    foot = ("This report was sent from EV AI on the computer it describes, to the address set in its Insights window. "
            "It lists only app names, website names, times and how many shorts were scrolled and watched and how many videos were watched. It does not include what was typed, read or what the videos were.")
    text += shorts_text + ["", foot]
    from html import escape as e
    h = [f'<div style="font-family:Segoe UI,Arial,sans-serif;max-width:560px;color:#1f2430">',
         f'<h2 style="margin:0 0 4px">EV AI usage report</h2><div style="color:#667;margin-bottom:14px">{e(label.capitalize())} ({e(when)})</div>']
    if "error" in s or s.get("message"):
        h.append(f"<p>{e(s.get('error') or s.get('message'))}</p>")
        for head, items in rows:
            h.append(f'<h3 style="margin:16px 0 6px;font-size:14px;border-bottom:1px solid #ccd;padding-bottom:3px">{e(head)}</h3>'
                     '<ul style="margin:0;padding-left:18px;line-height:1.5">' + "".join(f"<li>{e(x)}</li>" for x in items) + "</ul>")
    else:
        h.append(f'<p style="font-size:18px;margin:0 0 12px"><b>Total time on this computer: {e(str(s["total"]))}</b></p>')
        if daily_html:
            h.append('<h3 style="margin:16px 0 6px;font-size:14px;border-bottom:1px solid #ccd;padding-bottom:3px">Day by day</h3>')
            for d in daily_html:
                if not d["active"]:
                    h.append(f'<p style="margin:6px 0;color:#889"><b>{e(d["label"])}</b>: nothing recorded</p>'); continue
                h.append(f'<p style="margin:10px 0 2px"><b>{e(d["label"])}</b> &nbsp;&middot;&nbsp; {e(d["total"])}</p>'
                         '<div style="margin:0 0 4px 12px;line-height:1.5">'
                         + (f'<div><span style="color:#667">Shorts and videos:</span> {e(_count_words(d["shorts"], d["videos"], d["watched"]))}</div>' if d["shorts"] or d["videos"] or d["watched"] else "")
                         + (f'<div><span style="color:#667">Apps:</span> {e(", ".join(d["apps"]))}</div>' if d["apps"] else "")
                         + (f'<div><span style="color:#667">Websites:</span> {e(", ".join(d["sites"]))}</div>' if d["sites"] else "") + "</div>")
        for head, items in rows:
            h.append(f'<h3 style="margin:16px 0 6px;font-size:14px;border-bottom:1px solid #ccd;padding-bottom:3px">{e(head)}</h3>'
                     '<ul style="margin:0;padding-left:18px;line-height:1.5">' + "".join(f"<li>{e(x)}</li>" for x in items) + "</ul>")
    h.append(f'<p style="color:#778;font-size:12px;margin-top:18px">{e(foot)}</p></div>')
    return f"EV AI usage report: {label} ({when})", "\n".join(text), "".join(h)


def build(period: str = "week") -> tuple[str, str]:
    """(subject, plain-text body) for `period`."""
    sub, text, _ = build_full(period)
    return sub, text


def recipients() -> list[str]:
    """The main address plus the optional second one (no duplicates, invalid ones skipped)."""
    out: list[str] = []
    for key in ("parent_email", "parent_email2"):
        a = (user_prefs.get(key) or "").strip()
        if valid(a) and a.lower() not in [x.lower() for x in out]:
            out.append(a)
    return out


def _send_one(to: str, subject: str, body: str, html: str) -> dict:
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
    return dict(r)


def send(period: str = "week") -> dict:
    to = (user_prefs.get("parent_email") or "").strip()
    if not valid(to):
        return {"error": "Type the parent's email address in Insights first."}
    subject, body, html = build_full(period)
    results = {a: _send_one(a, subject, body, html) for a in recipients()}
    first = results.get(to) or next(iter(results.values()))
    r = dict(first)
    failed = [a for a, x in results.items() if "error" in x]
    if "error" not in first and failed:
        r["warning"] = "Could not send to: " + ", ".join(failed)
    if "error" not in first:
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
