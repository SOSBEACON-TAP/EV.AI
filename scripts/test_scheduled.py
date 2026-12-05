import sys, tempfile
from datetime import datetime, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import scheduled_sends as s
s._PATH = Path(tempfile.mkdtemp()) / "s.json"
assert "error" in s.add("fax", "a", "b", when="2030-01-01T10:00")
assert "error" in s.add("email", "a@b.com", "hi", when="garbage")
assert "error" in s.add("email", "a@b.com", "hi", when="2001-01-01T10:00")
r = s.add("email", "a@b.com", "hi", "Sub", in_minutes=1); assert r["status"] == "scheduled"
w = s.add("whatsapp", "Mom", "good morning", when=(datetime.now() + timedelta(hours=3)).isoformat(timespec="minutes"))
sent = []
assert s.run_due(send_email=lambda i: sent.append(i) or {"status": "sent"}) == []          # nothing due yet
done = s.run_due(now=datetime.now() + timedelta(minutes=5), send_email=lambda i: sent.append(i) or {"status": "sent"},
                 send_whatsapp=lambda i: {"error": "x"})
assert [d["id"] for d in done] == [r["id"]] and done[0]["status"] == "sent" and len(sent) == 1
assert not s.run_due(now=datetime.now() + timedelta(minutes=5), send_email=lambda i: sent.append(i) or {})   # no double send
done = s.run_due(now=datetime.now() + timedelta(hours=4), send_whatsapp=lambda i: {"error": "WhatsApp not open"})
assert done[0]["status"] == "failed" and "not open" in done[0]["note"]
assert len(s.pending()) == 0 and len(s.recent()) == 2
x = s.add("email", "a@b.com", "later", in_minutes=500); assert s.cancel(x["id"]) and not s.cancel(x["id"])
print("scheduled sends OK")
