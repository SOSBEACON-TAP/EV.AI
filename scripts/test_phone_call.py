"""CALL PHONE picks a sensible way and never opens an unrelated program on its own."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import devices, user_prefs, winapps
from tools import phone_call as pc

store = {"call_route": "auto"}
user_prefs.get = lambda k, _g=user_prefs.get: store.get(k, user_prefs.DEFAULTS[k])
log = []
pc._call_from_computer = lambda n, l: (log.append("tel") or True, "tel opened")
devices.call_via_phone = lambda n, l="": (log.append("phone") or True, "phone ringing")
pc.webbrowser.open = lambda u: log.append(u)
pc.sys.platform = "linux"                                   # WhatsApp falls back to WhatsApp Web
def run(route="", number="+919876543210"):
    log.clear(); return pc.place_call(number, "Mom", route), list(log)

# auto: Phone Link first, then the connected phone, then WhatsApp
winapps.phone_link_installed = lambda refresh=False: True; devices.connected_id = lambda: "dev"
res, seen = run(); assert res[2] == "computer" and seen == ["tel"]
winapps.phone_link_installed = lambda refresh=False: False
res, seen = run()
assert res[2] == "phone" and seen == ["phone"]            # no Phone Link: tel: is NOT used, the phone is
devices.connected_id = lambda: ""
res, seen = run()
assert res[2] == "whatsapp" and seen == ["https://wa.me/919876543210"], (res, seen)
# WhatsApp needs a country code
res, _ = run(number="9876543210"); assert not res[0] and "country code" in res[1]
# explicit choices
assert run("whatsapp")[0][2] == "whatsapp" and run("computer")[1] == ["tel"] and run("phone")[0][2] == "phone"
print("phone call routes OK")
