import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import usage_sync as u
s = u.seal("ABCDE12345", {"v": 1, "from": "phone", "days": [{"d": "2026-01-01", "t": 5, "a": [["Chrome é", 5]]}]})
assert u.unseal("ABCDE12345", s)["days"][0]["a"][0][0] == "Chrome é"
assert u.unseal("ZZZZZ12345", s) is None and u.unseal("ABCDE12345", "junk") is None
assert u.topic("ABCDE12345", "pc") == "ev-abcde12345-usage-pc"
print("usage sync OK")
