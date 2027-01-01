"""
core/meet_tools.py
------------------
What the Chrome extension's Meet panel asks EV to do: translate a caption line, and solve a maths question.
Works on text only; no audio is ever sent to EV. `ask_ai(prompt) -> str` is supplied by the caller (so this is testable).
"""
from __future__ import annotations

import json
import re
import threading
from collections import OrderedDict

from core import mathsolver

LANGUAGES = ("English", "Tamil", "Hindi", "Malayalam", "Telugu", "Kannada", "Bengali", "Marathi", "Gujarati", "Punjabi",
             "Urdu", "French", "Spanish", "German", "Portuguese", "Italian", "Russian", "Arabic", "Japanese", "Korean",
             "Chinese (Simplified)", "Indonesian", "Turkish")
MAX_CAPTION = 800

_TRANSLATE_PROMPT = (
    "You translate one line of a live meeting caption. This is TRANSLATION, not transcription or summary: keep the "
    "exact meaning, tone and every detail; do not add, remove, explain or answer anything in it.\n"
    "Translate into: {target}.{source}\n"
    "If the line is already in {target}, return it unchanged. If a word or phrase is unclear, ambiguous or looks like a "
    "speech-recognition mistake, still give your best translation but set \"uncertain\" to true.\n"
    "Reply with ONLY this JSON, nothing else: {{\"lang\": \"<language name of the original line>\", "
    "\"translation\": \"<translated line>\", \"uncertain\": true or false}}\n"
    "LINE:\n{text}"
)

_cache: "OrderedDict[tuple[str, str, str], dict]" = OrderedDict()
_lock = threading.Lock()


def _parse_json(reply: str) -> dict | None:
    m = re.search(r"\{.*\}", str(reply), re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group())
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def translate(text: str, target: str, ask_ai, source: str = "") -> dict:
    """Returns {"translation", "lang", "uncertain"} (or {"error"})."""
    text = re.sub(r"\s+", " ", str(text or "")).strip()[:MAX_CAPTION]
    target = target if target in LANGUAGES else "English"
    if not text:
        return {"error": "Nothing to translate."}
    key = (target, text, source if source in LANGUAGES else "")
    with _lock:
        if key in _cache:
            _cache.move_to_end(key)
            return dict(_cache[key])
    src = f" The speaker is probably using {source}." if source and source.lower() != "auto" and source in LANGUAGES else ""
    reply = ask_ai(_TRANSLATE_PROMPT.format(target=target, source=src, text=text))
    d = _parse_json(reply)
    if d and str(d.get("translation", "")).strip():
        out = {"translation": str(d["translation"]).strip()[:2 * MAX_CAPTION], "lang": str(d.get("lang", "") or "")[:30],
               "uncertain": bool(d.get("uncertain", False))}
    else:                                   # the AI ignored the format: use its words, and say the result is uncertain
        plain = str(reply).strip()
        if not plain or plain == "...":                 # the AI used up its words thinking and said nothing
            return {"error": "No translation came back. Try again."}
        return {"translation": plain[:2 * MAX_CAPTION], "lang": "", "uncertain": True}     # not cached: the next try may do better
    with _lock:
        _cache[key] = out
        while len(_cache) > 200:
            _cache.popitem(last=False)
    return dict(out)


def solve_math(question: str, ask_ai, mode: str = "steps") -> dict:
    question = str(question or "").strip()[:3000]
    if not question:
        return {"error": "Type a question first."}
    mode = mode if mode in dict(mathsolver.MODES) else "steps"
    try:
        sol = mathsolver.solve(question, ask_ai=ask_ai, mode=mode)
    except mathsolver.MathError as e:
        return {"error": str(e)}
    return {"text": mathsolver.as_text(sol, mode), "answer": sol.answer, "verified": bool(sol.verified),
            "method": sol.method, "topic": sol.topic,
            "steps": [{"title": s.title, "math": s.math, "why": s.why} for s in sol.steps if s.kind != "answer"]}


def handle(kind: str, data: dict, ask_ai) -> dict:
    """Entry point for the bridge: kind is 'translate' or 'math'."""
    if kind == "translate":
        return translate(data.get("text", ""), str(data.get("target", "English")), ask_ai, str(data.get("source", "")))
    if kind == "math":
        return solve_math(data.get("question", ""), ask_ai, str(data.get("mode", "steps")))
    return {"error": "unknown request"}
