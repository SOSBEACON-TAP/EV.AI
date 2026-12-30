"""Free AI + offline AI: provider choice without a key, token refresh, fallback to Ollama, Ollama helper (fake server)."""
import json, os, sys, threading, types
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
for k in ("AI_PROVIDER", "AI_API_KEY", "AI_MODEL", "AI_BASE_URL", "AI_FALLBACK_PROVIDER", "AI_FALLBACK_KEY",
          "GROQ_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY"):
    os.environ.pop(k, None)

# ---- a fake `openai` package
class _Err(Exception):
    status_code = 500
class AuthenticationError(_Err): status_code = 401
class APIConnectionError(_Err): pass
class RateLimitError(_Err): status_code = 429
class APIStatusError(_Err): pass
CALLS = []
BEHAVE = {"ev_free": "ok"}
class _Msg:
    def __init__(self, text): self.content, self.tool_calls = text, None
class _Resp:
    def __init__(self, text): self.choices = [types.SimpleNamespace(message=_Msg(text))]
class OpenAI:
    def __init__(self, api_key=None, base_url=None):
        self.api_key, self.base_url = api_key, base_url
        self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=self._create))
    def _create(self, **kw):
        kind = "ev_free" if "functions/v1" in (self.base_url or "") else "local"
        CALLS.append((kind, self.api_key, kw["model"]))
        beh = BEHAVE.get(kind, "ok")
        if beh == "ratelimit": raise RateLimitError("limit")
        if beh == "auth": raise AuthenticationError("auth")
        if beh == "down": raise APIConnectionError("down")
        return _Resp(f"reply from {kind}")
fake = types.ModuleType("openai")
for n in ("OpenAI", "AuthenticationError", "APIConnectionError", "RateLimitError", "APIStatusError"):
    setattr(fake, n, globals()[n])
sys.modules["openai"] = fake

# ---- a fake Ollama
STATE = {"models": []}
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        body = json.dumps({"models": [{"name": n} for n in STATE["models"]]}).encode()
        self.send_response(200); self.send_header("content-length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_POST(self):
        n = int(self.headers.get("content-length", 0)); req = json.loads(self.rfile.read(n))
        self.send_response(200); self.end_headers()
        for line in ({"status": "pulling", "total": 100, "completed": 40}, {"status": "pulling", "total": 100, "completed": 100},
                     {"status": "success"}):
            self.wfile.write((json.dumps(line) + "\n").encode()); self.wfile.flush()
        STATE["models"].append(req["name"])
srv = HTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()

from core import local_ai
local_ai.HOST = f"http://127.0.0.1:{srv.server_port}"
assert local_ai.models() == [] and local_ai.running() and not local_ai.is_ready()
seen = []
ok, msg = local_ai.pull("llama3.2", lambda p, t: seen.append(p))
assert ok and seen == [40, 100, 0] and local_ai.is_ready() and local_ai.pick_model("llama3.2") == "llama3.2"
assert local_ai.pick_model("") == "llama3.2" and local_ai.pick_model("nope") == "llama3.2"
local_ai.HOST = "http://127.0.0.1:9"
assert local_ai.models() is None and not local_ai.running() and not local_ai.is_ready()
local_ai.HOST = f"http://127.0.0.1:{srv.server_port}"

# ---- Brain
from core import brain as B, cloud
from core.brain import Brain, BrainError
cloud.get = lambda: types.SimpleNamespace(signed_in=True, _token=lambda: "USER-TOKEN")
b = Brain()
assert b.provider == "ev_free" and b.is_configured and b.model == "openai/gpt-oss-120b", (b.provider, b.model)
assert b.ask("hi") == "reply from ev_free" and CALLS[-1] == ("ev_free", "USER-TOKEN", "openai/gpt-oss-120b")
cloud.get = lambda: types.SimpleNamespace(signed_in=False, _token=lambda: None)          # no cloud account: public key
b2 = Brain(); b2.ask("hi"); assert CALLS[-1][1] == cloud.SUPABASE_KEY
# limit reached -> the offline AI takes over (Ollama is ready), then the main one is tried again later
BEHAVE["ev_free"] = "ratelimit"
b3 = Brain()
assert b3.ask("hello") == "reply from local" and b3.using_fallback and CALLS[-1][0] == "local" and CALLS[-1][2] == "llama3.2"
# no internet -> also the offline AI
BEHAVE["ev_free"] = "down"; assert Brain().ask("x") == "reply from local"
BEHAVE["ev_free"] = "auth"; assert Brain().ask("x") == "reply from local"
# nothing offline available -> a clear error
STATE["models"].clear()
try:
    Brain().ask("x"); raise SystemExit("should fail")
except BrainError as e:
    assert "sign-in" in str(e) or "free AI" in str(e), str(e)
BEHAVE["ev_free"] = "down"
try:
    Brain().ask("x"); raise SystemExit("should fail")
except BrainError as e:
    assert "internet" in str(e)
# the offline AI chosen on purpose needs no key and no cloud
STATE["models"].append("llama3.2")
bl = Brain(provider="local", model="llama3.2")
assert bl.is_configured and bl.ask("hi") == "reply from local"
# personal keys are ignored: everybody uses EV's free AI
from config import settings as _st
_st.AI_API_KEY = "k"; _st.AI_PROVIDER = "groq"
_b = Brain()
assert _b.provider == "ev_free" and _b._keys == ["keyless"], (_b.provider, _b._keys)
print("free ai OK")
# per-mode models: Friday/Tars use the quick model, Gideon thinks harder, the rest keep the main one
from core.modes import Mode as _M
_bm = Brain()
for _mode, _want in ((_M.NORMAL, "openai/gpt-oss-120b"), (_M.AUTOMATIC, "llama-3.3-70b-versatile"),
                     (_M.SERIOUS, "llama-3.3-70b-versatile"), (_M.DEEP_THINKING, "openai/gpt-oss-120b"),
                     (_M.ULTRON, "openai/gpt-oss-120b")):
    _bm.set_mode(_mode)
    assert _bm._model_for_mode() == _want, (_mode, _bm._model_for_mode())
print("per-mode models OK")
