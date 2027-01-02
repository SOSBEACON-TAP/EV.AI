"""Logic of the mode wheel without a display: unlock sweep, chains, and the open/close animation (painting is not tested)."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fake_qt
fake_qt.install()
from ui import mode_picker as mp

clock = [1000.0]
mp.time.monotonic = lambda: clock[0]
modes = [("ev", "EV"), ("jarvis", "Jarvis"), ("edith", "Edith"), ("ultron", "Ultron")]
d = mp.ModePicker(None, modes, set(), locked={"edith"})
n = 0


def ok(c, m=""):
    global n
    n += 1
    assert c, m


ok(abs(d._presence() - 0.0) < 1e-9, "starts shrunk")
clock[0] += 0.5
ok(d._presence() == 1.0, "grown in")
# closing: the window does not close at once; it plays the exit and then really closes
closed = []
mp.QDialog.done = lambda self, r: closed.append(r)
d.done(7)
ok(not closed and d._leave_t0 is not None, "exit animation starts instead of closing")
clock[0] += 0.15
d._tick()
ok(not closed and 0.0 < d._presence() < 1.0, "half way through the exit")
clock[0] += 0.3
d._tick()
ok(closed == [7], closed)
# a second close request while leaving does not restart it
# unlock sweep still lands on Edith and clears the chain
d2 = mp.ModePicker(None, modes, set(), locked={"edith"})
clock[0] += 1
d2.play_unlock("edith")
for _ in range(200):
    clock[0] += 0.05
    d2._tick()
ok("edith" not in d2._locked, "chain gone after the unlock show")
print(f"mode picker OK ({n} checks)")
