"""Backup AI provider: switches when the main one is rate-limited or too big, then returns."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.brain import Brain, BrainError

os.environ.update({"AI_FALLBACK_PROVIDER": "gemini", "AI_FALLBACK_KEY": "fbkey", "AI_FALLBACK_MODEL": ""})
os.environ.pop("AI_API_KEY_2", None); os.environ.pop("AI_API_KEY_3", None)

def make(err):
    b = Brain(api_key="mainkey", provider="groq", model="m-main")
    b._init_client = lambda key: setattr(b, "_client", object())
    b._init_client("x"); b._init_error = None
    calls = []
    def groq(): calls.append(("groq", b.model)); raise BrainError(err)
    def gem(): calls.append(("gemini", b.model)); return "hello from backup"
    b._ask_groq, b._ask_gemini = groq, gem
    return b, calls

for err in ("AI service rate limit reached — try again in a moment.", "This request is too big for the AI plan in use (413). Try..."):
    b, calls = make(err)
    assert b.ask("hi") == "hello from backup", calls
    assert calls == [("groq", "m-main"), ("gemini", "gemini-3.8-flash")], calls
    assert b.using_fallback and b.provider == "gemini"
    assert b.ask("again") == "hello from backup"          # stays on backup during cooldown
    b._fallback_until = time.time() - 1                    # cooldown over: main is tried again
    try:
        b.ask("third")
    except BrainError:
        pass
    assert calls[-1][0] == "gemini" and b.provider == "gemini"   # main failed again -> backup again
    b._fallback_until = time.time() - 1
    b._ask_groq = lambda: "main is back"
    assert b.ask("x") == "main is back" and not b.using_fallback and b.provider == "groq" and b.model == "m-main"

# no backup configured -> error passes through
os.environ["AI_FALLBACK_KEY"] = ""
b, calls = make("AI service rate limit reached — try again in a moment.")
try:
    b.ask("hi"); raise SystemExit("should have raised")
except BrainError:
    pass
# an unrelated error does not trigger the backup
os.environ["AI_FALLBACK_KEY"] = "fbkey"
b, calls = make("AI service error (500).")
try:
    b.ask("hi"); raise SystemExit("should have raised")
except BrainError:
    assert not b.using_fallback
print("fallback tests passed")
