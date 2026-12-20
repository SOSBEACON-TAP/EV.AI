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
print("shorts OK")
