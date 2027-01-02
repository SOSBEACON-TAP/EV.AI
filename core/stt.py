"""
core/stt.py
-----------
Speech to text for the Meet panel's live translation. A short piece of meeting audio (a few seconds, WebM/Opus from
Chrome) goes to EV's free AI server, which runs Whisper with a key that only the server holds. Nothing is kept here.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
import uuid

MAX_AUDIO = 900_000          # bytes; the server refuses more than 1 MB
_LANG_NAMES = {               # Whisper names its languages in English, lower case
    "english", "tamil", "hindi", "malayalam", "telugu", "kannada", "bengali", "marathi", "gujarati", "punjabi", "urdu",
    "french", "spanish", "german", "portuguese", "italian", "russian", "arabic", "japanese", "korean", "chinese",
    "indonesian", "turkish",
}
# What Whisper tends to invent out of silence or music.
_GHOSTS = re.compile(r"^(thank you\.?|thanks for watching\.?|thanks for watching!|please subscribe\.?|you\.?|bye\.?|\.+|♪+|music)$", re.I)


def _url() -> str:
    import config
    return config.OPENAI_COMPATIBLE["ev_free"][0].rstrip("/") + "/audio/transcriptions"


def _multipart(fields: dict[str, str], file_bytes: bytes, mime: str) -> tuple[bytes, str]:
    b = uuid.uuid4().hex
    out = bytearray()
    for k, v in fields.items():
        out += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    out += (f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="audio.webm"\r\n'
            f"Content-Type: {mime}\r\n\r\n").encode() + file_bytes + f"\r\n--{b}--\r\n".encode()
    return bytes(out), f"multipart/form-data; boundary={b}"


def clean(reply: dict) -> dict:
    """Whisper's verbose answer -> {"text", "language"}; drops segments that are probably silence or made up."""
    segs = reply.get("segments")
    parts: list[str] = []
    if isinstance(segs, list) and segs:
        for s in segs:
            if not isinstance(s, dict):
                continue
            if float(s.get("no_speech_prob", 0) or 0) > 0.6 or float(s.get("avg_logprob", 0) or 0) < -1.2:
                continue
            parts.append(str(s.get("text", "")).strip())
        text = " ".join(p for p in parts if p).strip()
    else:
        text = str(reply.get("text", "")).strip()
    if not text or _GHOSTS.match(text):
        text = ""
    lang = str(reply.get("language", "") or "").strip().lower()
    return {"text": text, "language": lang if lang in _LANG_NAMES else ""}


def transcribe(audio: bytes, mime: str = "audio/webm", language: str = "", prompt: str = "", opener=None) -> dict:
    """Returns {"text", "language"} (text is empty for silence) or {"error"}. `opener(request) -> (status, body_bytes)` is for tests."""
    if not 800 <= len(audio) <= MAX_AUDIO:
        return {"error": "That piece of audio was empty or too big."}
    if not str(mime).startswith("audio/"):
        mime = "audio/webm"
    fields = {}
    if re.fullmatch(r"[a-z]{2,3}", language or ""):
        fields["language"] = language
    if prompt:
        fields["prompt"] = prompt[:200]
    body, ctype = _multipart(fields, audio, mime.split(";")[0])
    from core.brain import Brain
    req = urllib.request.Request(_url(), data=body, method="POST",
                                 headers={"Content-Type": ctype, "Authorization": "Bearer " + Brain._free_token()})
    try:
        if opener is not None:
            status, raw = opener(req)
        else:
            with urllib.request.urlopen(req, timeout=30) as r:
                status, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read()
    except Exception:                                                       # noqa: BLE001
        return {"error": "Couldn't reach the speech service. Check the internet connection."}
    try:
        d = json.loads(raw or b"{}")
    except ValueError:
        d = {}
    if status != 200:
        msg = ""
        if isinstance(d, dict):
            e = d.get("error")
            msg = str(e.get("message", "") if isinstance(e, dict) else e or "")
        return {"error": msg[:200] or f"The speech service said no ({status})."}
    return clean(d) if isinstance(d, dict) else {"error": "The speech service gave an odd answer."}
