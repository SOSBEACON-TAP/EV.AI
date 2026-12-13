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
assert "youtube.com" in body and "does not include what was typed" in body and "sent from EV AI" in body
sent = []
from tools import mailer
mailer.send_email = lambda to, s, b, confirmed=False: sent.append((to, s, confirmed)) or {"status": "sent"}
store["parent_email"] = "mom@example.com"
assert pr.send("week") == {"status": "sent"} and len(sent) == 1 and sent[0][0] == "mom@example.com" and sent[0][1].startswith("EV AI usage report: the last 7 days (") and sent[0][2] is True
sub7, body7, html7 = pr.build_full("week")
assert "What was done each day:" in body7 and "What was done each day" in html7                                   # the week report goes day by day
from datetime import date, timedelta
app_usage.add_time("chrome.exe", 1800, date.today() - timedelta(days=2)); app_usage.add_site_time("youtube.com", 600, date.today() - timedelta(days=2))
sub7, body7, html7 = pr.build_full("week")
assert "apps: " in body7 and "websites: youtube.com 10m" in body7 and "nothing recorded" in body7 and "Websites: youtube.com 10m" in html7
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
