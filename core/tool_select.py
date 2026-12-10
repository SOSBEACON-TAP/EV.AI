"""Pick which tools to describe to the AI for one request.

EV has over a hundred tools. Describing all of them in every request costs
about 8,000 tokens, which is more than a free AI plan accepts in one request
(the "413" error). So each request carries only the tools that match what the
user just said, plus a small always-on set.
"""
import re

ALWAYS = {"get_datetime", "set_timer", "remember", "recall", "open_application",
          "open_website", "search_web", "get_system_info"}
DEFAULT_LIMIT = 28

_WORD = re.compile(r"[a-z0-9]+")
_STOP = {"the", "and", "for", "you", "with", "this", "that", "from", "your", "are", "can",
         "will", "when", "then", "into", "not", "has", "have", "use", "used", "its", "any",
         "all", "one", "per", "who", "what", "how", "was", "but", "out", "get", "set", "new"}


def _stem(w: str) -> str:
    for suf in ("ing", "es", "s", "ed"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def words(text: str) -> set[str]:
    return {_stem(w) for w in _WORD.findall((text or "").lower()) if len(w) >= 3 and w not in _STOP}


def select(tools: list, text: str, limit: int = DEFAULT_LIMIT) -> list:
    """Return the tools worth offering for `text` (the recent user messages)."""
    q = words(text)
    scored = []
    for t in tools:
        name_words = {_stem(p) for p in t.name.split("_") if len(p) >= 3}
        desc_words = words(t.description)
        score = 3 * len(q & name_words) + len(q & desc_words)
        if t.name in ALWAYS:
            score += 1000
        if score > 0:
            scored.append((score, t))
    scored.sort(key=lambda s: -s[0])
    return [t for _, t in scored[:limit]]
