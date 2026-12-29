"""The rules of EV's little games, with no screen code so they can be tested.

Tic-Tac-Toe and Rock-Paper-Scissors can be played against EV or against a friend (the moves travel over the EV
Friends channel, see core/friends.py). Snake and Memory match are for one player.
"""
import random
import re

# --------------------------------------------------------------------------- Tic-Tac-Toe
_LINES = ((0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6))


def ttt_winner(board: list) -> str:
    """'X' or 'O' when someone has three in a row, 'draw' when the board is full, '' while the game goes on."""
    for a, b, c in _LINES:
        if board[a] and board[a] == board[b] == board[c]:
            return board[a]
    return "" if "" in board else "draw"


def ttt_free(board: list) -> list:
    return [i for i, v in enumerate(board) if not v]


def _minimax(board: list, turn: str, me: str) -> int:
    w = ttt_winner(board)
    if w == me:
        return 1
    if w == "draw":
        return 0
    if w:
        return -1
    other = "O" if turn == "X" else "X"
    scores = []
    for i in ttt_free(board):
        board[i] = turn
        scores.append(_minimax(board, other, me))
        board[i] = ""
    return max(scores) if turn == me else min(scores)


def ttt_ai(board: list, me: str, level: str = "hard", rng=random) -> int:
    """EV's move. 'easy' picks any free square; 'hard' never loses."""
    free = ttt_free(board)
    if not free:
        return -1
    if level == "easy":
        return rng.choice(free)
    other = "O" if me == "X" else "X"
    best, best_moves = -2, []
    for i in free:
        board[i] = me
        score = _minimax(board, other, me)
        board[i] = ""
        if score > best:
            best, best_moves = score, [i]
        elif score == best:
            best_moves.append(i)
    return rng.choice(best_moves)


# --------------------------------------------------------------------------- Rock-Paper-Scissors
RPS_NAMES = {"r": "Rock", "p": "Paper", "s": "Scissors"}
_BEATS = {"r": "s", "p": "r", "s": "p"}


def rps_result(mine: str, theirs: str) -> str:
    """'win', 'lose' or 'draw' for the first player."""
    if mine == theirs:
        return "draw"
    return "win" if _BEATS[mine] == theirs else "lose"


def rps_ai(rng=random) -> str:
    return rng.choice("rps")


# --------------------------------------------------------------------------- Snake
class Snake:
    """A grid game: steer the snake to the food, don't hit a wall or yourself."""

    DIRS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}

    def __init__(self, cols: int = 20, rows: int = 16, rng=random):
        self.cols, self.rows, self.rng = cols, rows, rng
        self.body = [(cols // 2, rows // 2), (cols // 2 - 1, rows // 2), (cols // 2 - 2, rows // 2)]
        self.dir = "right"
        self._queued = "right"
        self.score = 0
        self.alive = True
        self.food = self._new_food()

    def _new_food(self):
        free = [(x, y) for x in range(self.cols) for y in range(self.rows) if (x, y) not in self.body]
        return self.rng.choice(free) if free else None

    def turn(self, name: str) -> None:
        """Ignored when it would reverse straight into the neck."""
        if name in self.DIRS:
            dx, dy = self.DIRS[name]
            cx, cy = self.DIRS[self.dir]
            if (dx, dy) != (-cx, -cy):
                self._queued = name

    def step(self) -> None:
        if not self.alive:
            return
        self.dir = self._queued
        dx, dy = self.DIRS[self.dir]
        hx, hy = self.body[0]
        head = (hx + dx, hy + dy)
        grows = head == self.food
        tail_free = self.body if grows else self.body[:-1]
        if not (0 <= head[0] < self.cols and 0 <= head[1] < self.rows) or head in tail_free:
            self.alive = False
            return
        self.body.insert(0, head)
        if grows:
            self.score += 1
            self.food = self._new_food()
            if self.food is None:                      # the whole board is full: you win
                self.alive = False
        else:
            self.body.pop()


# --------------------------------------------------------------------------- Memory match
MEMORY_SYMBOLS = ["★", "♥", "♦", "♣", "♠", "☀", "☂", "♫", "⚑", "✿"]


def memory_deck(pairs: int = 8, rng=random) -> list:
    symbols = MEMORY_SYMBOLS[:max(2, min(pairs, len(MEMORY_SYMBOLS)))] * 2
    rng.shuffle(symbols)
    return symbols


# --------------------------------------------------------------------------- friend games: what may travel
GAMES = ("ttt", "rps")
_OPS = ("invite", "accept", "decline", "move", "pick", "quit")
_ID_RE = re.compile(r"^[0-9a-f]{8}$")
GAME_TITLES = {"ttt": "Tic-Tac-Toe", "rps": "Rock-Paper-Scissors"}


def clean_game_message(o) -> dict | None:
    """Checks a game message that arrived from a friend and returns only the fields it may carry (or None)."""
    if not isinstance(o, dict):
        return None
    g, op, mid = o.get("g"), o.get("op"), o.get("id")
    if g not in GAMES or op not in _OPS or not isinstance(mid, str) or not _ID_RE.match(mid):
        return None
    out = {"g": g, "op": op, "id": mid}
    if op == "move":
        cell = o.get("cell")
        if g != "ttt" or isinstance(cell, bool) or not isinstance(cell, int) or not 0 <= cell <= 8:
            return None
        out["cell"] = cell
    elif op == "pick":
        pick = o.get("pick")
        if g != "rps" or pick not in ("r", "p", "s"):
            return None
        out["pick"] = pick
    return out


# --------------------------------------------------------------------------- imported HTML games
MAX_HTML_BYTES = 20 * 1024 * 1024


def _html_dir():
    from pathlib import Path
    from core import gamestats, userctx
    d = userctx.resolve(gamestats._dir() / "html_games")
    Path(d).mkdir(parents=True, exist_ok=True)
    return Path(d)


def list_html_games() -> list:
    return sorted(p for p in _html_dir().glob("*.htm*") if p.is_file())


def import_html_game(src) -> tuple:
    """Copies an .html/.htm file into EV's games folder. Returns (path, "") or (None, reason)."""
    from pathlib import Path
    import shutil
    src = Path(src)
    if src.suffix.lower() not in (".html", ".htm") or not src.is_file():
        return None, "Choose an .html file."
    if src.stat().st_size > MAX_HTML_BYTES:
        return None, "That file is too big (20 MB limit)."
    safe = re.sub(r"[^A-Za-z0-9 _.-]", "_", src.name)[:80] or "game.html"
    dest = _html_dir() / safe
    n = 1
    while dest.exists():
        dest = _html_dir() / f"{Path(safe).stem}-{n}{Path(safe).suffix}"
        n += 1
    shutil.copyfile(src, dest)
    return dest, ""
