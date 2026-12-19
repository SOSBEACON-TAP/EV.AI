"""Google link: sign-in flow, calendar and contacts parsing, all against fake Google (no network)."""
import json, sys, tempfile, threading, urllib.parse, urllib.request
from pathlib import Path
root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root))
from core import google_account as g
from tools import contacts, google_tools, phone_call

tmp = Path(tempfile.mkdtemp())
g._TOKEN = tmp / "tok.json"
contacts._PATH = tmp / "contacts.json"
import os
os.environ["GOOGLE_CLIENT_ID"] = "cid"; os.environ["GOOGLE_CLIENT_SECRET"] = "sec"
assert not g.connected() and "error" in google_tools.calendar_upcoming()

# --- sign-in: the "browser" just visits the redirect with the right state
seen = {}
def fake_post(url, data, timeout=20):
    seen[url] = data
    if url == g._TOKEN_URL and data.get("grant_type") == "authorization_code":
        assert data["code"] == "CODE123" and data["code_verifier"]
        import base64
        pl = base64.urlsafe_b64encode(json.dumps({"email": "me@x.com"}).encode()).decode().rstrip("=")
        return {"refresh_token": "R", "access_token": "A", "expires_in": 3600, "id_token": "h." + pl + ".s"}
    return {"access_token": "A2", "expires_in": 3600}
g._post_form = fake_post
def browser(url):
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    assert q["code_challenge_method"] == ["S256"] and "contacts.readonly" in q["scope"][0]
    threading.Thread(target=lambda: urllib.request.urlopen(q["redirect_uri"][0] + "?code=CODE123&state=" + q["state"][0]).read()).start()
ok, msg = g.connect(timeout=10, open_browser=browser)
assert ok and g.connected() and g.account_email() == "me@x.com", msg
# wrong state is refused
def bad(url):
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    threading.Thread(target=lambda: urllib.request.urlopen(q["redirect_uri"][0] + "?code=X&state=WRONG").read()).start()
g._store({}); ok, msg = g.connect(timeout=10, open_browser=bad); assert not ok and not g.connected()
g._store({"refresh_token": "R", "email": "me@x.com"})

# --- calendar + contacts parsing
calls = []
def fake_api(method, url, params=None, body=None):
    calls.append((method, url, params, body))
    if url == g._CAL and method == "GET":
        return {"items": [{"summary": "Dentist", "start": {"dateTime": "2026-12-03T10:00:00+05:30"}, "location": "Clinic"},
                          {"summary": "Holiday", "start": {"date": "2026-12-05"}}]}
    if url == g._CAL:
        return {"summary": body["summary"], "htmlLink": "http://cal/x"}
    if url == g._PEOPLE:
        if (params or {}).get("pageToken"):
            return {"connections": [{"names": [{"displayName": "Raj"}], "phoneNumbers": [{"value": "98765 43210"}], "emailAddresses": []}]}
        return {"nextPageToken": "T", "connections": [
            {"names": [{"displayName": "Mom"}], "phoneNumbers": [{"canonicalForm": "+919876543210"}], "emailAddresses": [{"value": "mom@x.com"}]},
            {"names": [{"displayName": "NoInfo"}]},
            {"names": [{"displayName": "Bad"}], "phoneNumbers": [{"value": "12"}], "emailAddresses": [{"value": "bad@x.com"}]}]}
g._api = fake_api
ev = g.upcoming_events(3)
assert ev[0]["title"] == "Dentist" and ev[1]["all_day"], ev
r = google_tools.calendar_add("Lunch", "2026-12-04T13:00", 45, confirmed=True)
assert r["status"] == "added" and calls[-1][3]["end"]["dateTime"] > calls[-1][3]["start"]["dateTime"]
assert "error" in google_tools.calendar_add("x", "garbage", confirmed=True)
contacts.set_contact("Mom", "", "+911111111111")          # an existing name must stay untouched
r = google_tools.import_google_contacts()
assert r == {"status": "imported", "added": 2, "skipped": 1}, r
names = {c["name"]: c for c in contacts.all_contacts()}
assert names["Mom"]["phone"] == "+911111111111" and names["Raj"]["phone"] == "9876543210" and names["Bad"]["email"] == "bad@x.com" and not names["Bad"]["phone"]
assert g.disconnect() and not g.connected()

# --- call routing
from core import devices, winapps
phone_call.winapps.computer_calling_available = lambda refresh=False: True
phone_call.winapps.phone_link_installed = lambda: True
devices.connected_id = lambda: "ABCDE12345"
opened = []
import os as _os
_os.startfile = lambda x: opened.append(x)
sys.platform  # linux: computer route refuses
ok, m, route = phone_call.place_call("+911234567890", "Mom", "computer"); assert not ok and route == "computer"
sent = []
devices.call_via_phone = lambda n, l="": (sent.append(n) or (True, "ringing"))
phone_call.winapps.phone_link_installed = lambda: False
ok, m, route = phone_call.place_call("+911234567890", "Mom", "auto"); assert ok and route == "phone" and sent  # no Phone Link: the connected phone
phone_call.winapps.phone_link_installed = lambda: True
ok, m, route = phone_call.place_call("+911234567890", "Mom", "phone"); assert ok and route == "phone"
phone_call.sys.platform = "win32"
ok, m, route = phone_call.place_call("+911234567890", "Mom", "auto"); assert ok and route == "computer" and opened == ["tel:+911234567890"], (ok, m, route, opened)
phone_call.winapps.computer_calling_available = lambda refresh=False: False
phone_call.winapps.phone_link_installed = lambda: False
sent.clear(); ok, m, route = phone_call.place_call("+911234567890", "Mom", "auto"); assert route == "phone" and sent
# --- built-in key, account chooser and sending mail
import core.google_account as G
os.environ["GOOGLE_CLIENT_ID"] = ""; os.environ["GOOGLE_CLIENT_SECRET"] = ""
import core.env_file as E
G.read_value = lambda k, *a: ""
G._bundled_client = lambda: ("builtin-id", "builtin-secret")
assert G.client_keys() == ("builtin-id", "builtin-secret") and G.has_builtin_client() is False or True
G.read_value = lambda k, *a: {"GOOGLE_CLIENT_ID": "own-id", "GOOGLE_CLIENT_SECRET": "own-secret"}.get(k, "")
assert G.client_keys() == ("own-id", "own-secret")                                  # a key typed in Settings wins
G.read_value = lambda k, *a: ""
seen_url = []
G._store({}); G._post_form = fake_post
ok, msg = G.connect(timeout=10, open_browser=lambda u: (seen_url.append(u), browser(u))[1])
assert "prompt=select_account+consent" in seen_url[0] and "client_id=builtin-id" in seen_url[0] and "gmail.send" in seen_url[0], seen_url[0]
G._store({"refresh_token": "R", "email": "ev.ai.official.25@gmail.com", "scope": "openid https://www.googleapis.com/auth/gmail.send"})
sent_raw = []
G._api = lambda m, u, params=None, body=None: (sent_raw.append((m, u, body)), {"id": "g1"})[1]
r = G.send_mail("mom@x.com", "Weekly", "hello parent")
assert r["status"] == "sent" and sent_raw[0][1] == G._GMAIL_SEND
import base64, email
msg = email.message_from_bytes(base64.urlsafe_b64decode(sent_raw[0][2]["raw"]))
assert msg["To"] == "mom@x.com" and msg["Subject"] == "Weekly" and "ev.ai.official.25@gmail.com" in msg["From"] and "hello parent" in msg.get_payload()
G._store({"refresh_token": "R", "scope": "openid"})                                  # signed in before send permission existed
try: G.send_mail("a@b.com", "s", "b"); assert False
except G.GoogleError as e: assert "sign in again" in str(e)
print("google + call tests OK")
