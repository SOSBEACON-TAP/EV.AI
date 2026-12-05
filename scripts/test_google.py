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
opened = []
import os as _os
_os.startfile = lambda x: opened.append(x)
sys.platform  # linux: computer route refuses
ok, m, route = phone_call.place_call("+911234567890", "Mom", "computer"); assert not ok and route == "computer"
sent = []
devices.call_via_phone = lambda n, l="": (sent.append(n) or (True, "ringing"))
ok, m, route = phone_call.place_call("+911234567890", "Mom", "auto"); assert ok and route == "phone" and sent  # no Windows here: falls back to phone
ok, m, route = phone_call.place_call("+911234567890", "Mom", "phone"); assert ok and route == "phone"
phone_call.sys.platform = "win32"
ok, m, route = phone_call.place_call("+911234567890", "Mom", "auto"); assert ok and route == "computer" and opened == ["tel:+911234567890"], (ok, m, route, opened)
phone_call.winapps.computer_calling_available = lambda refresh=False: False
sent.clear(); ok, m, route = phone_call.place_call("+911234567890", "Mom", "auto"); assert route == "phone" and sent
print("google + call tests OK")
