"""Mini-games: Tic-Tac-Toe (EV never loses), Rock-Paper-Scissors, Snake, Memory deck, and the friend-message filter."""
import random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import minigames as M

E = ""
assert M.ttt_winner(["X", "X", "X", E, E, E, E, E, E]) == "X" and M.ttt_winner(["O", E, E, "O", E, E, "O", E, E]) == "O"
assert M.ttt_winner([E] * 9) == "" and M.ttt_winner(["X", "O", "X", "X", "O", "O", "O", "X", "X"]) == "draw"
# hard EV takes the win and blocks
assert M.ttt_ai(["O", "O", E, "X", "X", E, E, E, E], "O") == 2
assert M.ttt_ai(["X", "X", E, E, "O", E, E, E, E], "O") == 2
assert M.ttt_ai([E] * 9, "X", "easy") in range(9) and M.ttt_ai(["X"] * 9, "O") == -1
# EV (hard) never loses to a random player, either side
rng = random.Random(7)
for games in range(60):
    ev_side = "X" if games % 2 == 0 else "O"
    board, turn = [E] * 9, "X"
    while not M.ttt_winner(board):
        mv = M.ttt_ai(board, turn, "hard", rng) if turn == ev_side else rng.choice(M.ttt_free(board))
        board[mv] = turn
        turn = "O" if turn == "X" else "X"
    assert M.ttt_winner(board) in (ev_side, "draw"), board
# rock paper scissors
assert M.rps_result("r", "s") == "win" and M.rps_result("r", "p") == "lose" and M.rps_result("s", "s") == "draw"
assert M.rps_ai(rng) in "rps"
# snake
sn = M.Snake(10, 8, random.Random(1))
sn.food = (9, 0)
sn.turn("left")                                         # reversing into the neck is ignored
sn.step(); assert sn.dir == "right" and sn.body[0] == (6, 4) and sn.alive
sn.food = (7, 4); sn.step(); assert sn.score == 1 and len(sn.body) == 4 and sn.food != (7, 4)
for _ in range(10):
    sn.step()
assert not sn.alive                                     # ran into the wall
sq = M.Snake(6, 6, random.Random(2)); sq.turn("up"); sq.step(); sq.turn("left"); sq.step(); sq.turn("down"); sq.step()
sq.turn("right"); sq.step(); assert not sq.alive or sq.body[0] != sq.body[1]
# memory deck
deck = M.memory_deck(8, random.Random(3)); assert len(deck) == 16 and all(deck.count(x) == 2 for x in deck)
# the filter for what a friend may send
ok = {"g": "ttt", "op": "move", "id": "abcdef01", "cell": 3}
assert M.clean_game_message({**ok, "evil": "x"}) == ok
for bad in (None, [], {**ok, "cell": 9}, {**ok, "cell": True}, {**ok, "cell": "3"}, {**ok, "id": "../etc"}, {**ok, "g": "chess"},
            {**ok, "op": "hack"}, {"g": "rps", "op": "pick", "id": "abcdef01", "pick": "x"},
            {"g": "rps", "op": "move", "id": "abcdef01", "cell": 1}):
    assert M.clean_game_message(bad) is None, bad
assert M.clean_game_message({"g": "rps", "op": "pick", "id": "abcdef01", "pick": "p"})["pick"] == "p"
print("minigames OK")
