import sys, tempfile
from datetime import datetime, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import app_usage, parent_report as pr, user_prefs
tmp = Path(tempfile.mkdtemp())
app_usage.DB_PATH = tmp / "u.db"
store = {}
user_prefs.get = lambda k, _g=user_prefs.get: store.get(k, user_prefs.DEFAULTS[k])
user_prefs.set_value = lambda k, v: store.__setitem__(k, v)
assert not pr.valid("nope") and pr.valid("mom@example.com")
assert "error" in pr.send("week")                                   # no address yet
app_usage.add_site_time("youtube.com", 600); app_usage.add_site_time("docs.google.com", 300)
sub, body = pr.build("today"); print(body)
assert "YouTube" in body and "youtube.com" not in body and "does not include what was typed" in body and "sent from EV AI" in body
sent = []
from tools import mailer
mailer.send_email = lambda to, s, b, confirmed=False: sent.append((to, s, confirmed)) or {"status": "sent"}
store["parent_email"] = "mom@example.com"
assert pr.send("week") == {"status": "sent"} and len(sent) == 1 and sent[0][0] == "mom@example.com" and sent[0][1].startswith("EV AI usage report: the last 7 days (") and sent[0][2] is True
sub7, body7, html7 = pr.build_full("week")
assert "DAY BY DAY" in body7 and "Day by day" in html7                                   # the week report goes day by day
from datetime import date, timedelta
app_usage.add_time("chrome.exe", 1800, date.today() - timedelta(days=2)); app_usage.add_site_time("youtube.com", 600, date.today() - timedelta(days=2))
sub7, body7, html7 = pr.build_full("week")
assert "Apps: " in body7 and "Websites: YouTube 10m" in body7 and "nothing recorded" in body7 and "YouTube 10m" in html7
assert store["parent_report_last"]
assert store["parent_email"] == "mom@example.com" and store["parent_report_weekly"] is True   # remembered, and weekly switched on by the first send
assert not pr.due()                                                 # just sent
assert pr.due(datetime.now() + timedelta(days=7, minutes=1))
store["parent_report_last"] = ""; assert not pr.due()          # never sends by itself before the first manual send
store["parent_email"] = "bad"; assert not pr.due()
# sent from the linked Google account when it may send, SMTP otherwise
from core import google_account as g
smtp_before = len(sent)
g.connected = lambda: True; g.has_scope = lambda n: True
via = []
g.send_mail = lambda to, sub, body, html="": via.append(to) or {"status": "sent"}
store["parent_email"] = "mom@example.com"
assert pr.send("week") == {"status": "sent"} and via == ["mom@example.com"] and len(sent) == smtp_before
g.send_mail = lambda to, sub, body, html="": (_ for _ in ()).throw(g.GoogleError("boom"))
assert pr.send("week") == {"status": "sent"} and len(sent) == smtp_before + 1        # Google failed: falls back to the Settings email account
print("parent report OK")

import re
for h in ("web.whatsapp.com", "meet.google.com", "docs.google.com", "news.example.com", "www.bbc.co.uk", "localhost"):
    print(h, "->", pr.site_name(h))
assert pr.site_name("web.whatsapp.com") == "WhatsApp Web" and pr.site_name("news.example.com") == "News Example" and pr.site_name("www.bbc.co.uk") == "Bbc"
assert pr.app_name("Searchhost") is None and pr.app_name("Applicationframehost") is None and pr.app_name("Gethelp") == "Get Help" and pr.app_name("Google Chrome") == "Google Chrome"
sub, text, html = pr.build_full("week")
assert not re.search(r"[A-Za-z0-9-]+\.(com|org|net|in|ai|tv)\b", text.replace("ev.ai", "")), text   # nothing that mail apps would turn into a link
print("no web addresses in the report OK")
