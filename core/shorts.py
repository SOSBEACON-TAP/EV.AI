"""
core/shorts.py
--------------
Counts the short videos you scroll through (YouTube Shorts, Instagram Reels, TikTok) so you can see how much
time goes into them. The Chrome extension reports one count per short; the totals stay on this PC.
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

VIDEO = "video"           # regular YouTube videos watched (kept beside the shorts, never mixed into them)
WATCHED = "watched"       # shorts that stayed on screen WATCH_SECONDS or more (scrolled = every short that appeared)
WATCH_SECONDS = 10
SITES = {"youtube": "YouTube Shorts", "instagram": "Instagram Reels", "tiktok": "TikTok"}
MILESTONE = 25            # EV says something every 25 shorts


def _path() -> Path:
    root = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent
    return root / "data" / "shorts_count.json"


def _load(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def record(site: str, n: int = 1, path: Path | None = None, today: str | None = None) -> tuple[int, bool]:
    """Adds n shorts. Returns (today's total, True if a new milestone of 25 was just passed)."""
    path = path or _path()
    if site not in SITES and site not in (VIDEO, WATCHED):
        return total(path=path, today=today), False
    day = today or date.today().isoformat()
    data = _load(path)
    days = data.setdefault(day, {})
    before = _shorts(days)
    days[site] = days.get(site, 0) + max(0, min(int(n), 50))
    after = _shorts(days)
    for old in sorted(data)[:-30]:            # keep the last 30 days
        data.pop(old, None)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")
    except OSError:
        pass
    return after, (after // MILESTONE) > (before // MILESTONE)


def _shorts(day: dict) -> int:
    return sum(n for s, n in day.items() if s in SITES)


def total(path: Path | None = None, today: str | None = None) -> int:
    return _shorts(_load(path or _path()).get(today or date.today().isoformat(), {}))


def videos(path: Path | None = None, today: str | None = None) -> int:
    return int(_load(path or _path()).get(today or date.today().isoformat(), {}).get(VIDEO, 0))


def watched(path: Path | None = None, today: str | None = None) -> int:
    return int(_load(path or _path()).get(today or date.today().isoformat(), {}).get(WATCHED, 0))


def day_watched(day_iso: str, path: Path | None = None) -> int:
    return int(_load(path or _path()).get(day_iso, {}).get(WATCHED, 0))


def range_watched(days: list[str], path: Path | None = None) -> int:
    data = _load(path or _path())
    return sum(int(data.get(x, {}).get(WATCHED, 0)) for x in days)


def day_counts(day_iso: str, path: Path | None = None) -> tuple[int, int]:
    """(shorts, videos) on one day."""
    d = _load(path or _path()).get(day_iso, {})
    return _shorts(d), int(d.get(VIDEO, 0))


def range_counts(days: list[str], path: Path | None = None) -> tuple[int, int]:
    data = _load(path or _path())
    return (sum(_shorts(data.get(x, {})) for x in days), sum(int(data.get(x, {}).get(VIDEO, 0)) for x in days))


def summary(path: Path | None = None, today: str | None = None) -> str:
    day = _load(path or _path()).get(today or date.today().isoformat(), {})
    vids = int(day.get(VIDEO, 0))
    wt = int(day.get(WATCHED, 0))
    vtxt = f" You watched {vids} YouTube video{'s' if vids != 1 else ''}." if vids else ""
    if not _shorts(day):
        return "You haven't scrolled any shorts today." + vtxt
    parts = ", ".join(f"{n} on {SITES[s]}" for s, n in day.items() if s in SITES)
    wtxt = f" {wt} of them you watched for {WATCH_SECONDS} seconds or more." if wt else ""
    return f"You have scrolled {_shorts(day)} shorts today: {parts}." + wtxt + vtxt
