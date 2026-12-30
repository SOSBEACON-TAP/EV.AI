"""
core/local_ai.py
----------------
EV's offline AI: Ollama running on this PC (http://127.0.0.1:11434). No key, no internet once a model is downloaded.
EV never installs programs silently: if Ollama is missing, the dialog sends the person to ollama.com/download, and
once it runs EV downloads the model (through Ollama's own API) with a progress bar.
"""
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

HOST = "http://127.0.0.1:11434"
DEFAULT_MODEL = "llama3.2"
DOWNLOAD_PAGE = "https://ollama.com/download"
_SIZES = {"llama3.2": "about 2 GB", "llama3.1:8b": "about 5 GB", "qwen2.5:7b": "about 5 GB"}


def _get(path: str, timeout: float = 2.0):
    with urllib.request.urlopen(HOST + path, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def exe() -> str | None:
    """Where ollama.exe is, or None when it is not installed."""
    found = shutil.which("ollama")
    if found:
        return found
    base = os.environ.get("LOCALAPPDATA", "")
    for p in (Path(base) / "Programs" / "Ollama" / "ollama.exe",
              Path(os.environ.get("PROGRAMFILES", "")) / "Ollama" / "ollama.exe"):
        try:
            if p.is_file():
                return str(p)
        except OSError:
            pass
    return None


def models() -> list | None:
    """Names of the downloaded models, or None when Ollama is not running."""
    try:
        return [m.get("name", "") for m in _get("/api/tags").get("models", []) if m.get("name")]
    except (urllib.error.URLError, OSError, ValueError, TimeoutError):
        return None


def running() -> bool:
    return models() is not None


def pick_model(wanted: str = "") -> str:
    """The model to use: the wanted one if it is downloaded, else the first downloaded one, else the default."""
    have = models() or []
    for name in have:
        if wanted and (name == wanted or name.split(":")[0] == wanted.split(":")[0]):
            return name
    return have[0] if have else (wanted or DEFAULT_MODEL)


def is_ready() -> bool:
    """Ollama runs and at least one model is downloaded."""
    return bool(models())


def start() -> bool:
    """Starts the Ollama server if it is installed but not running."""
    if running():
        return True
    path = exe()
    if not path:
        return False
    try:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
        subprocess.Popen([path, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         stdin=subprocess.DEVNULL, creationflags=flags, close_fds=True)
    except OSError:
        return False
    import time
    for _ in range(20):
        time.sleep(0.5)
        if running():
            return True
    return False


def size_hint(model: str) -> str:
    return _SIZES.get(model, "a few GB")


def pull(model: str, progress=None, should_stop=None) -> tuple[bool, str]:
    """Downloads a model through Ollama. progress(percent:int, text:str) is called while it downloads."""
    if not running() and not start():
        return False, "Ollama isn't running. Install it from ollama.com/download first."
    body = json.dumps({"name": model, "stream": True}).encode("utf-8")
    req = urllib.request.Request(HOST + "/api/pull", data=body, headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            for raw in r:
                if should_stop is not None and should_stop():
                    return False, "Cancelled."
                try:
                    d = json.loads(raw.decode("utf-8"))
                except ValueError:
                    continue
                if d.get("error"):
                    return False, str(d["error"])[:200]
                total, done = d.get("total") or 0, d.get("completed") or 0
                if progress is not None:
                    progress(int(done * 100 / total) if total else 0, d.get("status", ""))
                if d.get("status") == "success":
                    return True, f"{model} is ready."
        return (model in (models() or [])), "Finished."
    except (urllib.error.URLError, OSError, TimeoutError) as e:
        return False, f"Couldn't download the model: {e}"
