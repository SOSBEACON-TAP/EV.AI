"""Client side of the shared mail service, against a fake Apps Script (POST -> 302 -> GET result)."""
import http.server, json, sys, tempfile, threading
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import mail_relay as m, user_prefs
m._ID_FILE = Path(tempfile.mkdtemp()) / "id.txt"
store = {}
user_prefs.get = lambda k, _g=user_prefs.get: store.get(k, user_prefs.DEFAULTS[k])
seen = []
class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(302); self.send_header("Location", f"http://127.0.0.1:{self.server.server_port}/result"); self.end_headers()
    def do_GET(self):
        out = json.dumps({"ok": seen[-1]["to"] != "full@x.com", "error": "daily limit reached for this install"}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(out)
    def log_message(self, *a): pass
srv = http.server.HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
assert not m.available() and not m.enabled()                                   # no built-in address yet
store["mail_relay_url"] = f"http://127.0.0.1:{srv.server_port}/exec"
assert not m.available()                                                       # only https addresses are accepted
m.url = lambda: f"http://127.0.0.1:{srv.server_port}/exec"
i1 = m.install_id(); assert len(i1) == 32 and m.install_id() == i1             # stable per install
assert m.send("a@b.com", "Hi", "body", "me@x.com") == {"status": "sent", "via": "EV's shared mail service"}
assert seen[0] == {"install": i1, "to": "a@b.com", "subject": "Hi", "body": "body", "reply_to": "me@x.com"}
assert "daily limit" in m.send("full@x.com", "Hi", "b")["error"]
assert "error" in m.send("a@b.com", "Hi", "b", opener=lambda *a, **k: (_ for _ in ()).throw(__import__("urllib").error.URLError("offline")))
# mailer: without own account and without consent -> a clear error; with consent -> goes to the relay
from tools import mailer
from config import settings
settings.EMAIL_ADDRESS = ""; settings.EMAIL_APP_PASSWORD = ""
r = mailer.send_email("a@b.com", "Hi", "b", confirmed=True); assert "isn't configured" in r["error"], r
m.available = lambda: True; r = mailer.send_email("a@b.com", "Hi", "b", confirmed=True); assert "shared mail service" in r["error"]
store["mail_relay_ok"] = True; m.enabled = lambda: True
r = mailer.send_email("a@b.com", "Hi", "b", confirmed=True); assert r["status"] == "sent", r
print("mail relay client OK")
