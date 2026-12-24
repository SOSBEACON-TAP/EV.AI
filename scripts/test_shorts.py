import sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import shorts
p = Path(tempfile.mkdtemp()) / "s.json"
shorts.record("youtube", 3, path=p, today="2026-01-01"); shorts.record("video", 2, path=p, today="2026-01-01")
assert shorts.total(path=p, today="2026-01-01") == 3          # videos never count as shorts
assert shorts.videos(path=p, today="2026-01-01") == 2
assert shorts.day_counts("2026-01-01", path=p) == (3, 2)
assert shorts.range_counts(["2026-01-01", "2026-01-02"], path=p) == (3, 2)
assert "2 YouTube videos" in shorts.summary(path=p, today="2026-01-01")
shorts.record("watched", 2, path=p, today="2026-01-01")
assert shorts.total(path=p, today="2026-01-01") == 3          # watched is a separate number, never added to the scrolled total
assert shorts.watched(path=p, today="2026-01-01") == 2 and shorts.day_watched("2026-01-01", path=p) == 2
assert shorts.range_watched(["2026-01-01", "2026-01-02"], path=p) == 2
assert "2 of them you watched" in shorts.summary(path=p, today="2026-01-01")
from core import parent_report as pr
from datetime import date, timedelta
t, y = date.today().isoformat(), (date.today() - timedelta(days=1)).isoformat()
ph = pr.phone_shorts_from([{"d": y, "s": 10, "sw": 4}, {"d": t, "s": 7, "sw": 3}], "today")
assert ph["scrolled"] == 7 and ph["watched"] == 3, ph
ph = pr.phone_shorts_from([{"d": y, "s": 10, "sw": 4}, {"d": t, "s": 7, "sw": 3}], "week")
assert ph["scrolled"] == 17 and ph["watched"] == 7 and "17 shorts scrolled, 7 shorts watched" in pr.phone_words(ph)
assert pr.phone_shorts_from([], "week") is None
assert "last 7 days" in pr.phone_words(pr.phone_shorts_from([{"d": t, "s": 1, "sw": 0}], "month"))
assert pr._count_words(5, 1, 2) == "5 shorts scrolled, 2 shorts watched, 1 video watched"
print("shorts OK")
