"""
tools/photo_sorter.py
----------------------
Opens the Folder Sorter (assets/photo_sorter/index.html): one self-contained page that sorts a folder of photos and videos.
It needs a Chromium browser (Chrome, or Edge) because only those can open a folder for reading and writing, so EV starts one of
those directly instead of whatever the default browser is. Everything runs inside the browser: no server, no paid service.
"""
from __future__ import annotations

import os
import subprocess
import sys
import webbrowser
from pathlib import Path


def page_path() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    p = base / "assets" / "photo_sorter" / "index.html"
    if not p.exists():                                  # one-folder builds keep data next to the exe
        p = Path(__file__).resolve().parent.parent / "assets" / "photo_sorter" / "index.html"
    return p


def _candidates() -> list[tuple[str, str]]:
    pf, pf86, local = (os.environ.get(k, "") for k in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"))
    out = []
    for root in (pf, pf86, local):
        if root:
            out.append(("Chrome", os.path.join(root, "Google", "Chrome", "Application", "chrome.exe")))
    for root in (pf86, pf):
        if root:
            out.append(("Edge", os.path.join(root, "Microsoft", "Edge", "Application", "msedge.exe")))
    return out


def find_browser() -> tuple[str, str] | None:
    for name, path in _candidates():
        if os.path.exists(path):
            return name, path
    return None


def open_folder_sorter() -> dict:
    """Open the Folder Sorter in Chrome (or Edge). It asks which folders to sort; try it on a test folder first."""
    page = page_path()
    if not page.exists():
        return {"status": "error", "error": "The Folder Sorter page is missing from this install."}
    url = page.as_uri()
    found = find_browser()
    if found:
        name, exe = found
        try:
            subprocess.Popen([exe, url], close_fds=True)
            return {"status": "opened", "browser": name, "note": "Choose a folder, press Space to sort. Try a test folder first."}
        except Exception as e:                           # fall through to the default browser
            err = str(e)
    else:
        err = "Chrome or Edge not found"
    try:
        webbrowser.open(url)
        return {"status": "opened", "browser": "default",
                "note": f"{err}. Opened in your default browser; sorting real folders only works in Chrome or Edge, the Demo works anywhere."}
    except Exception as e:
        return {"status": "error", "error": str(e)}


open_photo_sorter = open_folder_sorter      # the old name keeps working
