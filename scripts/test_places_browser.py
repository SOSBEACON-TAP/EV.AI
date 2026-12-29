"""The browser-location helper: the page is served only with its token, and the answer posted back is read and checked."""
import json, sys, threading, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import places

fails = []
def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok: fails.append(what)

def fake_browser(answer, bad_token_first=False):
    def opener(url):
        def go():
            if bad_token_first:
                try:
                    urllib.request.urlopen(url.split("?")[0] + "?t=wrong")
                    check(False, "a wrong token is refused")
                except Exception:
                    check(True, "a wrong token is refused")
            page = urllib.request.urlopen(url).read().decode()
            check("getCurrentPosition" in page and "__TOKEN__" not in page, "the page asks the browser for the position")
            req = urllib.request.Request(url.replace("/?t=", "/pos?t="), data=json.dumps(answer).encode(), method="POST",
                                         headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req)
        threading.Thread(target=go, daemon=True).start()
    return opener

places._browser_cache.update(at=0.0, loc=None)
loc = places.browser_location(timeout=10, open_browser=fake_browser({"lat": 12.9716, "lon": 77.5946, "acc": 40}, True))
check(loc and loc["source"] == "google" and abs(loc["lat"] - 12.9716) < 1e-6 and loc["accuracy"] == 40, "a posted position comes back")
again = places.browser_location(timeout=1, open_browser=lambda u: (_ for _ in ()).throw(RuntimeError("must not reopen")))
check(again and again["lat"] == loc["lat"], "the answer is reused for a while, no second tab")
places._browser_cache.update(at=0.0, loc=None)
check(places.browser_location(timeout=5, open_browser=fake_browser({"error": "denied"})) is None, "a refusal gives None")
places._browser_cache.update(at=0.0, loc=None)
check(places.browser_location(timeout=5, open_browser=fake_browser({"lat": 0, "lon": 0})) is None, "an empty 0,0 position is not accepted")
check(places.browser_location(timeout=1, open_browser=lambda u: None) is None, "nobody answering times out with None")
print("places browser OK" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
