"""Games window logic (fake Qt): Tic-Tac-Toe and Rock-Paper-Scissors against EV and between two simulated friends."""
import sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fake_qt
fake_qt.install()
from core import friends as F, minigames as G
import ui.games_dialog as GD

class Relay:
    def __init__(self): self.log = []; self.n = 0
class Net:
    def __init__(self, r): self.r = r
    def post(self, topic, text):
        self.r.n += 1; self.r.log.append({"id": f"m{self.r.n:06d}", "time": int(time.time()), "topic": topic, "message": text, "event": "message"})
    def fetch(self, topics, since):
        ids = [e["id"] for e in self.r.log]; start = ids.index(since) + 1 if since in ids else 0
        return [e for e in self.r.log[start:] if e["topic"] in topics]
relay = Relay(); d = Path(tempfile.mkdtemp())
a = F.Friends(d / "a.json", Net(relay)); b = F.Friends(d / "b.json", Net(relay))
a.ensure_identity("Asha"); b.ensure_identity("Raj")
a.send_request(b.my_code()); ev = b.poll(); b.accept(ev[0]["fid"]); fa = a.poll()[0]["fid"]; fb = b.find("asha")

class _Th:                                   # run "background" sends at once so the test is deterministic
    def __init__(self, target=None, daemon=None): self.t = target
    def start(self): self.t()
GD.threading.Thread = _Th

cur = {"who": a}
F.get = lambda: cur["who"]
def make(who):
    cur["who"] = who
    dlg = GD.GamesDialog()
    dlg.me = who
    return dlg
da, db = make(a), make(b)
def send_as(dlg, fn):
    cur["who"] = dlg.me; fn()
def pump():
    for dlg in (da, db):
        cur["who"] = dlg.me
        for e in dlg.me.poll():
            if e["type"] == "game":
                dlg.on_game_event(e)

# -- vs EV: hard EV never loses
cur['who'] = a; da._refresh_opponents(); assert da.opp.currentData() == "ev"
da._open_ttt(); assert not da.ttt_online and da.match is None
for cell in (0, 1, 2, 3, 4, 5, 6, 7, 8):
    if da.ttt_over: break
    if da.ttt_board[cell] == "" and da.ttt_turn == da.ttt_mine:
        da._ttt_click(cell); fake_qt.flush_timers()
assert G.ttt_winner(da.ttt_board) in ("O", "draw"), da.ttt_board
da._ttt_again(); assert da.ttt_mine == "O"; fake_qt.flush_timers(); assert da.ttt_board.count("X") == 1   # EV opens

# -- rps vs EV
da._open_rps(); assert not da.rps_online
da._rps_pick("r"); assert da.rps_wins + da.rps_losses + da.rps_draws == 1

# -- friend tic-tac-toe
cur['who'] = a; da._back(); da._refresh_opponents(); cur['who'] = b; db._refresh_opponents(); cur['who'] = a
assert da.opp.findData(fa) >= 0, [da.opp.itemData(i) for i in range(da.opp.count())]
da.opp.setCurrentIndex(da.opp.findData(fa))
send_as(da, da._open_ttt); assert da.match["state"] == "waiting"
pump()
assert db.invite and db.banner.isVisible() and db.match is None
send_as(db, db._accept_invite); assert db.match["state"] == "playing" and db.ttt_mine == "O"
pump(); assert da.match["state"] == "playing" and da.ttt_mine == "X"
moves = [(da, 4), (db, 0), (da, 2), (db, 6), (da, 3), (db, 5), (da, 8), (db, 7), (da, 1)]
for dlg, cell in moves:
    assert dlg.ttt_turn == dlg.ttt_mine, (cell, dlg.ttt_board)
    send_as(dlg, lambda: dlg._ttt_click(cell)); pump()
assert da.ttt_over and db.ttt_over and da.ttt_board == db.ttt_board
# an illegal or out-of-turn move from the network is ignored
before = list(da.ttt_board)
da.on_game_event({"fid": fa, "name": "Raj", "game": {"g": "ttt", "op": "move", "id": da.match["id"], "cell": 0}})
assert da.ttt_board == before
# only the one who was O may start the next game
assert da.ttt_again.isVisible() != db.ttt_again.isVisible()
starter = da if da.ttt_again.isVisible() else db
other = db if starter is da else da
send_as(starter, starter._ttt_again); pump()
assert starter.ttt_mine == "X" and other.ttt_mine == "O" and not other.ttt_over and other.ttt_board == [""] * 9
# quitting tells the friend
send_as(da, da._back); pump()
assert db.match is None
# -- friend rock paper scissors, picks may arrive in any order
cur['who'] = a; da._refresh_opponents(); da.opp.setCurrentIndex(da.opp.findData(fa)); cur['who'] = b; db._refresh_opponents()
send_as(da, da._open_rps); pump()
send_as(db, db._accept_invite); pump()
assert da.match["state"] == "playing"
send_as(db, lambda: db._rps_pick("p")); pump()
assert da.rps_wins + da.rps_losses + da.rps_draws == 0
send_as(da, lambda: da._rps_pick("r")); pump()
assert (da.rps_wins, da.rps_losses) == (0, 1) and (db.rps_wins, db.rps_losses) == (1, 0), (da.rps_score.text(), db.rps_score.text())
# decline and busy handling
send_as(da, da._back); pump(); assert db.match is None
send_as(da, da._open_ttt); pump(); send_as(db, db._decline_invite); pump()
assert da.match is None
# junk invitation id / wrong match is ignored
db.on_game_event({"fid": fb, "name": "Asha", "game": {"g": "ttt", "op": "move", "id": "deadbeef", "cell": 1}})
# an invitation withdrawn before it is answered clears the banner; an old one is refused
send_as(da, da._open_ttt); pump(); assert db.invite and db.banner.isVisible()
send_as(da, da._back); pump(); assert db.invite is None and not db.banner.isVisible()
send_as(da, da._open_ttt); pump(); db.invite["at"] -= 100
send_as(db, db._accept_invite); pump(); assert db.match is None and da.match is None
send_as(da, da._back); pump()
# a forged "accept" in the middle of a running game does nothing
send_as(da, da._open_ttt); pump(); send_as(db, db._accept_invite); pump()
board = list(da.ttt_board); mine = da.ttt_mine
da.on_game_event({"fid": fa, "name": "Raj", "game": {"g": "ttt", "op": "accept", "id": da.match["id"]}})
assert da.ttt_mine == mine and da.ttt_board == board
send_as(da, da._back); pump()
print("games ui OK")
