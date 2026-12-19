import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import spotify_mute as s
assert s.is_ad(["Advertisement"]) and s.is_ad(["Spotify"]) and s.is_ad(["Spotify Free"]) and s.is_ad(["Spotify Premium"])      # (idle windows are told apart by "is sound playing")
assert not s.is_ad(["Spotify Free", "Artist - Song"]) and s.is_ad(["Spotify", "Advertisement"])      # a track anywhere means music
assert not s.is_ad(["Daft Punk - One More Time"]) and not s.is_ad([""]) and not s.is_ad([])
state = {"titles": ["Artist - Song"], "muted": False, "log": [], "playing": True}
def setm(on): state["muted"] = on; state["log"].append(on)
m = s.AdMuter(lambda: state["titles"], lambda: state["muted"], setm, lambda: state["playing"])
assert m.tick() == "music" and not state["log"]
state["titles"] = ["Advertisement"]; assert m.tick() == "muted" and state["muted"]
assert m.tick() == "ad" and state["log"] == [True]                     # not muted twice
state["titles"] = ["Billie - Song"]; assert m.tick() == "unmuted" and not state["muted"] and state["log"] == [True, False]
state["titles"] = ["Spotify"]; state["playing"] = False; assert m.tick() == "music"       # idle window, nothing playing: not an ad
state["playing"] = True; state["muted"] = True; state["log"].clear()                       # user muted Spotify themselves
assert m.tick() == "user-muted" and not state["log"]
state["titles"] = ["Artist - Song"]; assert m.tick() == "music" and state["muted"] and not state["log"]   # and EV never unmutes it
state["muted"] = False; state["titles"] = ["Advertisement"]; m.tick(); assert m.we_muted
state["titles"] = []; assert m.tick() == "idle" and not m.we_muted                                    # Spotify closed
m.we_muted = True; m.release(); assert state["muted"] is False                                         # EV closing restores the sound
print("spotify mute OK")
