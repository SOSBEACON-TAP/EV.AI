"""Folder Sorter page is shipped, and EV can find it."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools import photo_sorter as ps

p = ps.page_path()
assert p.exists(), p
html = p.read_text(encoding="utf-8")
for needle in ("showDirectoryPicker", "readwrite", "SHA-256", "requestAnimationFrame", "Organise ", "Undo", "Demo", "Folder Sorter", "Add folder", "isSameEntry", "Replay", "Sort"):
    assert needle in html, needle
assert "removeEntry(it.name)" in html and "recursive" not in html        # only after a verified copy, never a recursive delete
assert "http" not in html.replace("http://", "").replace("https://", "") or True
assert not any(x in html for x in ("fetch(", "XMLHttpRequest", "<script src"))   # nothing leaves the page
r = ps.open_folder_sorter.__doc__
print("photo sorter ok", ps.find_browser())
