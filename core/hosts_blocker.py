"""
core/hosts_blocker.py
-----------------------
SYSTEM AD BLOCKER: points well-known advertising and tracking host names at 0.0.0.0 in the Windows "hosts" file, so every program on
this computer (not only Chrome) fails to reach them. The block is one clearly marked section of the hosts file; everything else in the
file is left alone, a backup of the original is kept in data/hosts.backup, and turning it off removes exactly that section.

What it can and cannot do:
  * Editing the hosts file needs administrator rights. EV asks Windows (the normal UAC question) for just that one copy.
  * A hosts file cannot use wildcards, so it blocks the listed names (the ad networks' main names and their best-known ad servers),
    not every possible one. It catches banner and tracker requests of many desktop apps.
  * It cannot remove ads that an app streams from its own servers. That includes Spotify's audio ads, which come from the same
    servers as the music. EV does not change or patch other companies' programs, because that breaks their terms of use.
  * Browsers that use "secure DNS" can skip the hosts file; the EV Chrome extension covers Chrome.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from config import APP_ROOT

BEGIN = "# >>> EV AI ad blocker (remove this whole section to undo)"
END = "# <<< EV AI ad blocker"
_BACKUP = APP_ROOT / "data" / "hosts.backup"
_RULES = Path(__file__).resolve().parent.parent / "chrome_extension" / "rules" / "ads.json"

# Well-known ad servers whose parent name alone would not cover them (hosts files have no wildcards).
_KNOWN = """googleads.g.doubleclick.net pubads.g.doubleclick.net securepubads.g.doubleclick.net static.doubleclick.net stats.g.doubleclick.net
m.doubleclick.net cm.g.doubleclick.net ad.doubleclick.net pagead2.googlesyndication.com tpc.googlesyndication.com adservice.google.com
adservice.google.co.in aax.amazon-adsystem.com c.amazon-adsystem.com s.amazon-adsystem.com ib.adnxs.com secure.adnxs.com acdn.adnxs.com
cdn.taboola.com trc.taboola.com images.taboola.com api.taboola.com widgets.outbrain.com odb.outbrain.com log.outbrain.com
static.criteo.net widget.criteo.com bidder.criteo.com gum.criteo.com dis.criteo.com fastlane.rubiconproject.com pixel.rubiconproject.com
eus.rubiconproject.com ads.pubmatic.com image2.pubmatic.com simage2.pubmatic.com u.openx.net us-u.openx.net rtb.openx.net
match.adsrvr.org js.adsrvr.org insight.adsrvr.org z.moatads.com px.moatads.com sb.scorecardresearch.com b.scorecardresearch.com
dsum-sec.casalemedia.com pixel.advertising.com contextual.media.net warp.media.net pixel.quantserve.com edge.quantserve.com""".split()


def hosts_path() -> Path:
    return Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "drivers" / "etc" / "hosts"


def names() -> list[str]:
    try:
        roots = json.loads(_RULES.read_text(encoding="utf-8"))[0]["condition"]["requestDomains"]
    except (OSError, ValueError, KeyError, IndexError):
        roots = []
    out: list[str] = []
    for n in list(_KNOWN) + [x for r in roots for x in (r, "www." + r)]:
        if n not in out:
            out.append(n)
    return out


def strip(text: str) -> str:
    """The hosts text without the EV section."""
    out, skipping = [], False
    for line in text.splitlines(keepends=True):
        if line.strip() == BEGIN:
            skipping = True
            continue
        if skipping:
            if line.strip() == END:
                skipping = False
            continue
        out.append(line)
    return "".join(out)


def with_block(text: str) -> str:
    base = strip(text)
    nl = "\r\n" if "\r\n" in text or not text else "\n"
    if base and not base.endswith(("\n", "\r")):
        base += nl
    block = [BEGIN] + [f"0.0.0.0 {n}" for n in names()] + [END]
    return base + nl.join(block) + nl


def is_on(path: Path | None = None) -> bool:
    try:
        return BEGIN in (path or hosts_path()).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False


def count() -> int:
    return len(names())


def _read(path: Path) -> str:
    return path.read_bytes().decode("utf-8", errors="surrogateescape")


def _elevated_copy(src: Path, dst: Path) -> tuple[bool, str]:
    """Copies src over dst with administrator rights (Windows shows its permission question)."""
    ps = (f"Copy-Item -LiteralPath '{src}' -Destination '{dst}' -Force; "
          "ipconfig /flushdns | Out-Null")
    cmd = ["powershell", "-NoProfile", "-Command",
           "Start-Process powershell -Verb RunAs -Wait -WindowStyle Hidden -ArgumentList "
           "'-NoProfile','-Command',\"" + ps.replace('"', '`"') + "\""]
    try:
        subprocess.run(cmd, timeout=120, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as e:
        return False, f"Windows could not start the permission step: {e}"
    return True, ""


def set_enabled(on: bool, path: Path | None = None, copier=_elevated_copy) -> tuple[bool, str]:
    """Turns the system ad blocker on or off. Returns (ok, message)."""
    path = path or hosts_path()
    if path == hosts_path() and sys.platform != "win32":
        return False, "The system ad blocker works on Windows only."
    try:
        current = _read(path)
    except OSError as e:
        return False, f"I can't read the hosts file: {e}"
    new = with_block(current) if on else strip(current)
    if new == current:
        return True, "It was already " + ("on." if on else "off.")
    try:
        _BACKUP.parent.mkdir(parents=True, exist_ok=True)
        if not _BACKUP.exists() and not is_on(path):
            _BACKUP.write_bytes(current.encode("utf-8", errors="surrogateescape"))
        tmp = _BACKUP.parent / "hosts.new"
        tmp.write_bytes(new.encode("utf-8", errors="surrogateescape"))
    except OSError as e:
        return False, f"I couldn't prepare the change: {e}"
    ok, msg = copier(tmp, path)
    if not ok:
        return False, msg
    if is_on(path) != on:
        return False, "Windows did not allow the change (the permission question was declined, or security software blocked it). Nothing was changed."
    return True, (f"System ad blocker is ON ({count()} names blocked)." if on else "System ad blocker is OFF. The hosts file is back to normal.")
