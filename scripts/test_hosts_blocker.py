import sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import hosts_blocker as h
d = Path(tempfile.mkdtemp()); h._BACKUP = d / "hosts.backup"
f = d / "hosts"
orig = "# my hosts\r\n127.0.0.1 localhost\r\n10.0.0.5 nas.local\r\n"
f.write_bytes(orig.encode())
assert len(h.names()) > 250 and "pagead2.googlesyndication.com" in h.names() and "www.doubleclick.net" in h.names()
assert "open.spotify.com" not in h.names() and not any("spotify" in n for n in h.names())      # never blocks the music service
copy = lambda src, dst: (dst.write_bytes(src.read_bytes()), (True, ""))[1]
assert not h.is_on(f)
ok, m = h.set_enabled(True, f, copy); assert ok and h.is_on(f), m
t = f.read_bytes().decode(); assert t.startswith(orig) and "0.0.0.0 doubleclick.net" in t and t.count(h.BEGIN) == 1 and "\r\n" in t
ok, m = h.set_enabled(True, f, copy); assert ok and "already" in m and f.read_text().count(h.BEGIN) == 1      # idempotent
assert h._BACKUP.read_bytes().decode() == orig                                                                         # original saved once
ok, m = h.set_enabled(False, f, copy); assert ok and f.read_bytes().decode() == orig    # exact original back
# declined permission: nothing changes, honest message
ok, m = h.set_enabled(True, f, lambda s, d_: (True, "")); assert not ok and "did not allow" in m and not h.is_on(f)
# file without trailing newline, and an empty file
f.write_text("127.0.0.1 localhost"); h.set_enabled(True, f, copy); assert f.read_bytes().decode().startswith("127.0.0.1 localhost\n" + h.BEGIN)
h.set_enabled(False, f, copy); assert f.read_bytes().decode() == "127.0.0.1 localhost\n"
print("hosts blocker OK")
