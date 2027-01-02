"""Only one EV AI at a time: second copy exits and wakes the first; a closing copy lets a new one start; restart waits."""
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import single_instance as si

import random
PORT = random.randint(20000, 30000)
shown = []
n = 0


def ok(c, m=""):
    global n
    n += 1
    assert c, m


ok(si.acquire(lambda: shown.append(1), port=PORT) is True, "first copy starts")
# a second copy (another process) is refused and wakes the first
code = ("import sys; sys.path.insert(0, %r); from core import single_instance as si; "
        "sys.exit(0 if si.acquire(lambda: None, port=%d, wait=2) else 3)" % (str(Path(__file__).resolve().parent.parent), PORT))
r = subprocess.run([sys.executable, "-c", code], timeout=30)
ok(r.returncode == 3, "second copy must not start (rc %s)" % r.returncode)
time.sleep(0.2)
ok(shown == [1], shown)
# a background start does not wake the window
r = subprocess.run([sys.executable, "-c", code.replace("si.acquire(lambda: None,", "si.acquire(lambda: None, background=True,")], timeout=30)
ok(r.returncode == 3 and shown == [1], "background start leaves the window alone")
# after the first closes, a new one can start at once
si.release()
time.sleep(0.2)
ok(si.acquire(lambda: None, port=PORT, wait=2) is True and si._server is not None, "new copy starts after the old one closed")
si.release()
# a restart waits for the old copy and then takes over
ok(si.acquire(lambda: None, port=PORT) is True and si._server is not None, "the test copy must really hold the port")
env = dict(os.environ, EV_AI_RESTARTING="1")
p = subprocess.Popen([sys.executable, "-c", code.replace("wait=2", "wait=2")], env=env)
time.sleep(1.0)
ok(p.poll() is None, "the restarted copy is still waiting, not gone (exit %s)" % p.poll())
si.release()
ok(p.wait(timeout=20) == 0, "the restarted copy took over")
# something else on the port: EV AI still starts
import socket
s = socket.socket(); s.bind(("127.0.0.1", PORT + 1)); s.listen(1)
ok(si.acquire(lambda: None, port=PORT + 1, wait=1) is True, "a foreign program on the port never blocks EV AI")
s.close()
print(f"single instance OK ({n} checks)")
