"""Friends: two simulated users talk through a fake relay: request, accept, encrypted texts, calls, block, spam guard."""
import sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import friends as F

class Relay:
    def __init__(self): self.log = []; self.n = 0
    def user(self): return Net(self)
class Net:
    def __init__(self, r): self.r = r
    def post(self, topic, text):
        self.r.n += 1; self.r.log.append({"id": f"m{self.r.n:06d}", "time": int(time.time()), "topic": topic, "message": text, "event": "message"})
    def fetch(self, topics, since):
        ids = [e["id"] for e in self.r.log]; start = ids.index(since) + 1 if since in ids else 0
        return [e for e in self.r.log[start:] if e["topic"] in topics]

relay = Relay()
d = Path(tempfile.mkdtemp())
a = F.Friends(d / "a.json", relay.user()); b = F.Friends(d / "b.json", relay.user())
a.ensure_identity("Asha"); b.ensure_identity("Raj")
assert F.decode_code(a.my_code()) and not F.decode_code("EVF-AAAAA-AAAAA-B") and not F.decode_code("junk")
assert "error" in a.send_request(a.my_code()) and "error" in a.send_request("nonsense")
assert a.send_request(b.my_code()) == {"status": "requested"}
ev = b.poll(); assert [e["type"] for e in ev] == ["request"] and ev[0]["name"] == "Asha", ev
assert b.poll() == []                                                         # nothing twice
assert "error" in b.send_text(ev[0]["fid"], "hi")                              # not friends yet
assert b.accept(ev[0]["fid"])["status"] == "friends"
ev = a.poll(); assert [e["type"] for e in ev] == ["friend"] and ev[0]["name"] == "Raj"
fa, fb = ev[0]["fid"], b.find("asha")
assert a.safety_code(fa) == b.safety_code(fb) and len(a.safety_code(fa)) == 7, (a.safety_code(fa), b.safety_code(fb))
# encrypted text both ways
assert a.send_text(fa, "hello Raj")["status"] == "sent"
assert not any("hello" in e["message"] for e in relay.log)                     # relay never sees the text
ev = b.poll(); assert ev == [{"type": "message", "fid": fb, "name": "Asha", "text": "hello Raj"}], ev
b.send_text(fb, "hey!"); assert a.poll()[0]["text"] == "hey!"
assert a.poll() == [] and b.poll() == []                                       # own echoes are ignored
assert [h["who"] for h in a.history(fa)] == ["me", "them"]
# call
c = a.start_call(fa); assert c["url"] == "https://meet.jit.si/" + c["room"] and c["room"].startswith("evcall-")
ev = b.poll(); assert ev[0]["type"] == "call" and ev[0]["room"] == c["room"]
b.decline_call(fb, c["room"]); assert a.poll()[0]["type"] == "declined"
# friend games: moves travel sealed, junk is dropped
inv = {"g": "ttt", "op": "invite", "id": "0a1b2c3d"}
assert a.send_game(fa, inv)["status"] == "sent" and "error" in a.send_game(fa, {"g": "ttt", "op": "move", "id": "0a1b2c3d", "cell": 9})
assert not any("0a1b2c3d" in e["message"] for e in relay.log)
ev = b.poll(); assert ev == [{"type": "game", "fid": fb, "name": "Asha", "game": inv}], ev
assert b.send_game(fb, {"g": "ttt", "op": "move", "id": "0a1b2c3d", "cell": 4})["status"] == "sent"
assert a.poll()[0]["game"]["cell"] == 4 and a.poll() == []
assert "error" in a.send_game("nobody", inv)
# a stranger who knows the topic but not the key cannot inject
x = F.Friends(d / "x.json", relay.user()); x.ensure_identity("Eve")
topic = a.d["friends"][fa]["topic"]; relay.user().post(topic, "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"); assert a.poll() == []
# forged inbox junk is ignored
relay.user().post(F.inbox_topic(a.d["me"]["id"]), '{"t":"req","id":"../../etc","name":"x","pub":"zz"}'); assert a.poll() == []
# block and spam guard
assert x.send_request(a.my_code())["status"] == "requested"
ev = a.poll(); a.decline(ev[0]["fid"], block=True)
x.send_request(a.my_code()); assert a.poll() == []                              # blocked: ignored
for i in range(7):
    y = F.Friends(d / f"y{i}.json", relay.user()); y.ensure_identity(f"Spam{i}"); y.send_request(a.my_code())
got = [e for e in a.poll() if e["type"] == "request"]; assert len(got) == 4, len(got)   # Eve already used one of the five per hour
# both ask each other at once = friends
p = F.Friends(d / "p.json", relay.user()); q = F.Friends(d / "q.json", relay.user()); p.ensure_identity("P"); q.ensure_identity("Q")
p.send_request(q.my_code()); q.send_request(p.my_code())
assert any(e["type"] == "friend" for e in p.poll() + q.poll() + p.poll())
assert p.find("q") and q.find("p") and p.safety_code(p.find("q")) == q.safety_code(q.find("p"))
# reload from disk keeps friends
a2 = F.Friends(d / "a.json", relay.user()); assert a2.find("raj") == fa
print("friends OK")
