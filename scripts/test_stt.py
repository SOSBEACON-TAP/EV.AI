"""Live listening on the PC side: Whisper answer cleaning, the upload format, and audio -> translation (no network)."""
import base64
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import meet_tools, stt

n = 0


def ok(c, m=""):
    global n
    n += 1
    assert c, m


# 1. silence and invented phrases are dropped, low-confidence pieces too
ok(stt.clean({"text": "Thank you.", "language": "english"}) == {"text": "", "language": "english"}, "ghost phrase")
ok(stt.clean({"text": "x", "language": "klingon"})["language"] == "", "unknown language")
segs = [{"text": " vanakkam ", "no_speech_prob": 0.05, "avg_logprob": -0.3}, {"text": " noise ", "no_speech_prob": 0.9, "avg_logprob": -0.2},
        {"text": " junk ", "no_speech_prob": 0.1, "avg_logprob": -2.0}, {"text": " everyone ", "no_speech_prob": 0.1, "avg_logprob": -0.5}]
ok(stt.clean({"segments": segs, "language": "tamil"}) == {"text": "vanakkam everyone", "language": "tamil"}, "segments filtered")

# 2. the upload is multipart with the audio, and the answer comes back
seen = {}


def opener(req):
    seen["url"], seen["ctype"], seen["body"], seen["auth"] = req.full_url, req.headers["Content-type"], req.data, req.headers["Authorization"]
    return 200, json.dumps({"text": "vanakkam everyone", "language": "tamil"}).encode()


audio = b"\x1aE\xdf\xa3" + bytes(2000)
r = stt.transcribe(audio, "audio/webm;codecs=opus", language="ta", opener=opener)
ok(r == {"text": "vanakkam everyone", "language": "tamil"}, r)
ok(seen["url"].endswith("/audio/transcriptions"), seen["url"])
ok(seen["ctype"].startswith("multipart/form-data; boundary="), seen["ctype"])
ok(audio in seen["body"] and b'name="language"' in seen["body"] and seen["auth"].startswith("Bearer "), "body")
ok("error" in stt.transcribe(b"tiny", opener=opener), "too small")
ok("error" in stt.transcribe(bytes(stt.MAX_AUDIO + 1), opener=opener), "too big")
ok("busy" in stt.transcribe(audio, opener=lambda q: (429, b'{"error":{"message":"The speech service is busy."}}'))["error"], "server message shown")

# 3. audio -> text -> translation
asked = []


def ai(prompt):
    asked.append(prompt)
    return '{"lang": "Tamil", "translation": "Hello, everyone", "uncertain": false}'


b64 = base64.b64encode(audio).decode()
r = meet_tools.listen(b64, "audio/webm", "English", ai, "", transcribe=lambda raw, mime, language="": {"text": "vanakkam everyone", "language": "tamil"})
ok(r == {"original": "vanakkam everyone", "translation": "Hello, everyone", "lang": "Tamil", "uncertain": False}, r)
r = meet_tools.listen(b64, "audio/webm", "English", ai, "", transcribe=lambda raw, mime, language="": {"text": "good morning", "language": "english"})
ok(r["translation"] == "good morning" and len(asked) == 1, "already in the target language: no AI call")
r = meet_tools.listen(b64, "audio/webm", "English", ai, "", transcribe=lambda raw, mime, language="": {"text": "", "language": ""})
ok(r["original"] == "" and r["translation"] == "", "silence")
ok("error" in meet_tools.listen("@@not base64", "audio/webm", "English", ai), "bad audio")
seen_lang = []
meet_tools.listen(b64, "audio/webm", "English", ai, "Tamil", transcribe=lambda raw, mime, language="": seen_lang.append(language) or {"text": "", "language": ""})
ok(seen_lang == ["ta"], "chosen spoken language is passed as a hint")
print(f"stt OK ({n} checks)")
