"""Settings survive a fresh folder: backup -> new folder -> restore, without overwriting."""
import os, sqlite3, sys, tempfile
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import carry_over as c

t = Path(tempfile.mkdtemp())
old, new, store = t / "old", t / "new", t / "store"
(old / "data" / "update_stage").mkdir(parents=True); (old / "database").mkdir()
(old / ".env").write_text("AI_API_KEY=abc\n")
(old / "data" / "user_prefs.json").write_text('{"theme":"red"}')
(old / "data" / "google_token.json").write_text("{}")
(old / "data" / "update_stage" / "big.bin").write_text("x")
(old / "data" / "apply_update.bat").write_text("x")
(old / "data" / "whatsapp_profile").mkdir(); (old / "data" / "whatsapp_profile" / "x").write_text("x")
con = sqlite3.connect(old / "database" / "memory.db"); con.execute("create table m(a)"); con.execute("insert into m values (7)"); con.commit()

assert c.backup(old, store) == 4, c.backup(old, store)
assert not (store / "data" / "update_stage").exists() and not (store / "data" / "apply_update.bat").exists()
assert not (store / "data" / "whatsapp_profile").exists()
assert c.backup(old, store) == 0                                    # nothing changed
(old / "data" / "user_prefs.json").write_text('{"theme":"blue","x":1}')
assert c.backup(old, store) == 1                                    # only the changed file

(new / "data").mkdir(parents=True)                                  # a fresh download: has only its own files
(new / "data" / "user_prefs.json").write_text('{"theme":"default"}')   # already exists: must not be overwritten
n = c.restore(new, store)
assert n == 3, n
assert (new / ".env").read_text() == "AI_API_KEY=abc\n"
assert (new / "data" / "user_prefs.json").read_text() == '{"theme":"default"}'
assert (new / "data" / "google_token.json").exists()
assert sqlite3.connect(new / "database" / "memory.db").execute("select a from m").fetchone()[0] == 7
assert (new / "data" / c.MARKER).exists()
(new / ".env").unlink()
assert c.restore(new, store) == 0 and not (new / ".env").exists()   # runs once per folder
assert c.restore(t / "nothing", t / "no_store") == 0
print("carry-over tests passed")
