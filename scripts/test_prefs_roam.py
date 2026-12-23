import json, os, shutil, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import user_prefs as up

tmp = Path(tempfile.mkdtemp())
os.environ["EV_PREFS_ROAM"] = str(tmp / "roam" / "user_prefs.json")
local = tmp / "app" / "data" / "user_prefs.json"
up._path = lambda: local
up.set_value("theme", "custom") if "theme" in up.DEFAULTS else None
key = next(k for k, v in up.DEFAULTS.items() if isinstance(v, bool))
up.set_value(key, not up.DEFAULTS[key])
assert Path(os.environ["EV_PREFS_ROAM"]).exists()
shutil.rmtree(tmp / "app")                 # simulate an update replacing the folder
up._SEEDED = False
assert up.get(key) == (not up.DEFAULTS[key]), "settings lost"
assert local.exists(), "not restored locally"
print("prefs roam OK")
