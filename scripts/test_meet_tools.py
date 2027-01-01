import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import meet_tools as T

asked = []


def fake(prompt):
    asked.append(prompt)
    line = prompt.split("LINE:\n")[-1] if "LINE:\n" in prompt else prompt
    if "vanakkam" in line:
        return 'Sure: {"lang": "Tamil", "translation": "Hello, everyone", "uncertain": false}'
    if "unclear" in line:
        return '{"lang": "Hindi", "translation": "Maybe: open the door", "uncertain": true}'
    if "Reply with ONLY this JSON" in prompt:
        return "just some words"
    return "STEP: Given || r = 7 || only value\nANSWER: 153.86"


r = T.translate("vanakkam everyone", "English", fake)
assert r == {"translation": "Hello, everyone", "lang": "Tamil", "uncertain": False}, r
n = len(asked)
assert T.translate("  vanakkam   everyone ", "English", fake) == r and len(asked) == n, "cached, whitespace-insensitive"
assert "Translate into: Hindi." in (T.translate("vanakkam everyone", "Hindi", fake) and asked[-1]), "target in prompt"
r = T.translate("unclear sentence", "English", fake)
assert r["uncertain"] is True and r["lang"] == "Hindi", r
r = T.translate("plain text", "English", fake)
assert r["uncertain"] is True and r["translation"] == "just some words", r
assert "error" in T.translate("   ", "English", fake)
assert "Translate into: English." in (T.translate("x" * 5000, "Klingon", fake) and asked[-1]), "unknown language falls back"
assert len(asked[-1]) < 2500, "long lines are cut"
# math goes through the exact solver without the AI
k = len(asked)
m = T.handle("math", {"question": "3x + 7 = 22", "mode": "steps"}, fake)
assert m["answer"] == "x = 5" and m["verified"] and m["method"] == "solver" and len(asked) == k, m
assert len(m["steps"]) >= 4 and "Step 1" in m["text"], m
m = T.handle("math", {"question": "area of a circle with radius 7"}, fake)
assert m["method"] == "ai" and m["verified"] is False and m["answer"] == "153.86", m
assert "error" in T.handle("math", {"question": ""}, fake)
assert "error" in T.handle("nope", {}, fake)
# an empty "..." reply is an error, and a reply that is not JSON is never cached
calls = []
def flaky(prompt):
    calls.append(1)
    return "..." if len(calls) == 1 else "plain words"
T._cache.clear()
assert "error" in T.translate("unique line one", "English", flaky)
r1 = T.translate("unique line one", "English", flaky)
assert r1["translation"] == "plain words" and r1["uncertain"] is True
T.translate("unique line one", "English", flaky)
assert len(calls) == 3, "non-JSON answers must not be cached"
print("meet tools OK")
