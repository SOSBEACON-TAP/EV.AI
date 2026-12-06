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
assert pr.send("week") == {"status": "sent"} and sent == [("mom@example.com", "EV AI usage report: the last 7 days", True)]
assert store["parent_report_last"]
assert store["parent_email"] == "mom@example.com" and store["parent_report_weekly"] is True   # remembered, and weekly switched on by the first send
assert not pr.due()                                                 # just sent
assert pr.due(datetime.now() + timedelta(days=7, minutes=1))
store["parent_report_last"] = ""; assert not pr.due()          # never sends by itself before the first manual send
store["parent_email"] = "bad"; assert not pr.due()
print("parent report OK")
