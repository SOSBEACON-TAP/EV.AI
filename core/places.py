"""
core/places.py
--------------
Location radar data for the PC.
  * approximate_location(): where this computer's internet connection appears to be (city level, from the IP address).
    A PC has no GPS, so this is only accurate to about the city. The phone's radar uses real GPS.
  * nearby_places(): real places around a point from OpenStreetMap (Overpass API).
Both make one internet request and only when you press the button.
"""

from __future__ import annotations

import json
import math
import urllib.parse
import urllib.request

UA = {"User-Agent": "EV-AI-Desktop/1.0 (educational radar)"}


def distance_m(lat1, lon1, lat2, lon2) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def bearing_deg(lat1, lon1, lat2, lon2) -> float:
    p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def compass(deg: float) -> str:
    return ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][int(((deg + 22.5) % 360) / 45)]


def nice(m: float) -> str:
    return f"{int(m)} m" if m < 1000 else f"{m / 1000:.1f} km"


_PS_LOCATION = (
    "Add-Type -AssemblyName System.Device; $w = New-Object System.Device.Location.GeoCoordinateWatcher('High'); "
    "$null = $w.TryStart($false, [TimeSpan]::FromSeconds(8)); $c = $w.Position.Location; "
    "if ($c -and -not $c.IsUnknown) { '{0},{1},{2}' -f $c.Latitude, $c.Longitude, $c.HorizontalAccuracy }"
)


def parse_ps_location(out: str) -> tuple[float, float, float] | None:
    """'28.61,77.2,35' -> (lat, lon, accuracy_m). Culture-safe (accepts decimal commas never; PowerShell -f uses invariant here)."""
    parts = [p.strip() for p in (out or "").strip().split(",")]
    if len(parts) != 3:
        return None
    try:
        lat, lon, acc = float(parts[0]), float(parts[1]), float(parts[2])
    except ValueError:
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat == 0 and lon == 0):
        return None
    return lat, lon, acc


def windows_location(timeout: float = 15) -> dict | None:
    """The position Windows itself knows (Wi-Fi / GPS, needs Settings > Privacy > Location on), or None."""
    import subprocess, sys
    if sys.platform != "win32":
        return None
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", _PS_LOCATION], capture_output=True, text=True,
                             timeout=timeout, creationflags=0x08000000).stdout
    except Exception:
        return None
    got = parse_ps_location(out)
    if not got:
        return None
    lat, lon, acc = got
    return {"lat": lat, "lon": lon, "city": "your position", "region": "", "country": "", "accuracy": acc, "source": "windows"}


_BROWSER_PAGE = """<!doctype html><meta charset="utf-8"><title>EV AI location</title>
<body style="font-family:Segoe UI,sans-serif;background:#0a1626;color:#e8f6ff;padding:40px">
<h2>EV AI would like your location</h2>
<p id="m">Choose Allow in the box your browser shows. Chrome finds you with Google's location service (Wi-Fi), usually within a few
metres to a few hundred. Nothing is sent anywhere except back to EV AI on this PC.</p>
<script>
var token = "__TOKEN__";
function send(o) {
  fetch("/pos?t=" + token, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(o)})
    .then(function () { document.getElementById("m").textContent = o.error ? "Not shared (" + o.error + "). You can close this tab."
                                                                           : "Done. EV AI has your position. You can close this tab."; });
}
navigator.geolocation.getCurrentPosition(
  function (p) { send({lat: p.coords.latitude, lon: p.coords.longitude, acc: p.coords.accuracy}); },
  function (e) { send({error: e.message || "denied"}); },
  {enableHighAccuracy: true, timeout: 40000, maximumAge: 0});
</script>"""

_browser_cache: dict = {"at": 0.0, "loc": None}


def browser_location(timeout: float = 75, open_browser=None) -> dict | None:
    """Asks the person's browser for their position (Chrome uses Google's location service). A one-time page on this PC's
    own loopback address is opened; the browser shows its Allow box, and the answer comes straight back here. Returns the
    position, or None when it was declined, timed out, or no browser opened. The last answer is reused for 10 minutes."""
    import http.server
    import secrets
    import time
    import webbrowser
    now = time.time()
    if _browser_cache["loc"] and now - _browser_cache["at"] < 600:
        return dict(_browser_cache["loc"])
    token = secrets.token_urlsafe(16)
    got: dict = {}

    class H(http.server.BaseHTTPRequestHandler):
        timeout = 5                       # an idle pre-connect socket from the browser must not block the page
        def log_message(self, *a):
            pass

        def _ok_host(self) -> bool:
            return (self.headers.get("Host") or "").split(":")[0] in ("127.0.0.1", "localhost")

        def _tok(self) -> bool:
            return urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("t", [""])[0] == token

        def do_GET(self):
            if not (self._ok_host() and self._tok()):
                self.send_response(403)
                self.end_headers()
                return
            page = _BROWSER_PAGE.replace("__TOKEN__", token).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(page)

        def do_POST(self):
            if not (self._ok_host() and self._tok()):
                self.send_response(403)
                self.end_headers()
                return
            try:
                size = min(int(self.headers.get("Content-Length") or 0), 2000)
                got.update(json.loads(self.rfile.read(size).decode() or "{}"))
            except ValueError:
                pass
            self.send_response(204)
            self.end_headers()

    try:
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        srv.daemon_threads = True
    except OSError:
        return None
    srv.timeout = 0.5
    url = f"http://127.0.0.1:{srv.server_address[1]}/?t={token}"
    try:
        (open_browser or webbrowser.open)(url)
    except Exception:
        srv.server_close()
        return None
    end = time.time() + timeout
    try:
        while time.time() < end and not got:
            srv.handle_request()
    finally:
        srv.server_close()
    try:
        lat, lon, acc = float(got["lat"]), float(got["lon"]), float(got.get("acc") or 0)
    except (KeyError, TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat == 0 and lon == 0):
        return None
    loc = {"lat": lat, "lon": lon, "city": "your position", "region": "", "country": "", "accuracy": acc, "source": "google"}
    _browser_cache.update(at=time.time(), loc=loc)
    return dict(loc)


def geocode(text: str, timeout: float = 10) -> dict | None:
    """Turn a place name the user typed ('Anna Nagar, Chennai') into a position (OpenStreetMap Nominatim)."""
    try:
        url = "https://nominatim.openstreetmap.org/search?format=json&limit=1&q=" + urllib.parse.quote(text)
        d = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read().decode())
        if not d:
            return None
        name = d[0].get("display_name", text).split(",")
        return {"lat": float(d[0]["lat"]), "lon": float(d[0]["lon"]), "city": ", ".join(n.strip() for n in name[:2]),
                "region": "", "country": "", "source": "typed"}
    except Exception:
        return None


def approximate_location(timeout: float = 8) -> dict | None:
    """{lat, lon, city, region, country} from the IP address, or None."""
    try:
        req = urllib.request.Request("https://ipapi.co/json/", headers=UA)
        d = json.loads(urllib.request.urlopen(req, timeout=timeout).read().decode())
        if "latitude" not in d:
            return None
        return {"lat": float(d["latitude"]), "lon": float(d["longitude"]), "city": d.get("city", ""),
                "region": d.get("region", ""), "country": d.get("country_name", "")}
    except Exception:
        return None


def build_query(lat: float, lon: float, radius: int) -> str:
    return ("[out:json][timeout:15];("
            f'node(around:{radius},{lat},{lon})[amenity~"^(hospital|clinic|pharmacy|police|fire_station|atm|bank|restaurant|cafe|fast_food|fuel|school|toilets|drinking_water|bus_station)$"];'
            f'node(around:{radius},{lat},{lon})[shop~"^(supermarket|convenience)$"];'
            ");out 80;")


def parse_places(text: str, lat: float, lon: float) -> list[dict]:
    out = []
    for e in json.loads(text).get("elements", []):
        tags = e.get("tags") or {}
        if "lat" not in e or "lon" not in e:
            continue
        kind = tags.get("amenity") or tags.get("shop") or "place"
        name = tags.get("name") or kind.replace("_", " ").capitalize()
        out.append({"name": name, "kind": kind.replace("_", " "), "meters": distance_m(lat, lon, e["lat"], e["lon"]),
                    "bearing": bearing_deg(lat, lon, e["lat"], e["lon"])})
    return sorted(out, key=lambda p: p["meters"])


def nearby_places(lat: float, lon: float, radius: int = 1000, timeout: float = 25) -> list[dict]:
    data = ("data=" + urllib.parse.quote(build_query(lat, lon, radius))).encode()
    req = urllib.request.Request("https://overpass-api.de/api/interpreter", data=data, headers=UA)
    return parse_places(urllib.request.urlopen(req, timeout=timeout).read().decode(), lat, lon)
