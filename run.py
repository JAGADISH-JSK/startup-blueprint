"""Launch the local app and reuse Ollama, or start a private CPU runtime."""
import os
import shutil
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from threading import Timer, Thread
from urllib.request import build_opener, ProxyHandler

import json
import sqlite3
from importlib.util import find_spec

ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / ".runtime"
EXE = RUNTIME / "portable" / "ollama.exe"
LOCAL = EXE.exists() and (RUNTIME / "models" / "manifests").exists()
PORT = 11439 if LOCAL else 11434
URL = f"http://127.0.0.1:{PORT}"
APP = "http://127.0.0.1:8765"
STOP = RUNTIME / "stop-request"
opener = build_opener(ProxyHandler({}))


def ready(url):
    try:
        with opener.open(url, timeout=1) as response:
            return response.status == 200
    except OSError:
        return False


def check_setup():
    missing = [p for p in ("uvicorn", "fastapi", "httpx", "pydantic", "pypdf", "python_multipart")
               if find_spec(p) is None]
    if sys.version_info < (3, 11):
        sys.exit("Blueprint requires Python 3.11 or later.")
    if missing:
        sys.exit("Missing packages: " + ", ".join(missing) + ". Run python -m pip install -r requirements.txt")
    try:
        db = sqlite3.connect(":memory:")
        db.execute("CREATE VIRTUAL TABLE probe USING fts5(body)")
        db.close()
    except sqlite3.Error:
        sys.exit("Install a Python build with SQLite FTS5 support.")


def check_model():
    try:
        with opener.open(URL + "/api/tags", timeout=3) as response:
            models = json.load(response)["models"]
        if not any(m["name"] == "granite4:micro" for m in models):
            print("Granite is missing from", URL, "— see README.md. History is available.")
            return
        with opener.open(URL + "/api/ps", timeout=2) as response:
            running = json.load(response)["models"]
        active = next((m for m in running if m["name"] == "granite4:micro"), None)
        print("Granite ready.", "GPU memory in use." if active and active.get("size_vram") else
              "No GPU use reported for the model yet.")
    except (OSError, KeyError, ValueError, TypeError):
        print("Ollama is not ready. Saved plans remain available.")


def start_model():
    if ready(URL + "/api/tags"):
        return None
    binary = EXE if LOCAL else shutil.which("ollama")
    if not binary:
        print("Ollama unavailable. See README.md for setup.")
        return None
    env = dict(os.environ, OLLAMA_HOST=URL, OLLAMA_NO_CLOUD="1",
               OLLAMA_NUM_PARALLEL="1", OLLAMA_MAX_LOADED_MODELS="1",
               OLLAMA_KEEP_ALIVE="45s", OLLAMA_CONTEXT_LENGTH="4096")
    if LOCAL:
        env["OLLAMA_MODELS"] = str(RUNTIME / "models")
    RUNTIME.mkdir(exist_ok=True)
    with (RUNTIME / "ollama.log").open("wb") as log:
        proc = subprocess.Popen([str(binary), "serve"], env=env, stdout=log, stderr=log,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    for _ in range(60):
        if proc.poll() is not None or ready(URL + "/api/tags"):
            break
        time.sleep(.25)
    return proc


def watch_stop(server):
    while not server.should_exit:
        if STOP.exists():
            STOP.unlink(missing_ok=True)
            server.should_exit = True
            return
        time.sleep(.5)


if __name__ == "__main__":
    os.chdir(ROOT)
    RUNTIME.mkdir(exist_ok=True)
    if "--stop" in sys.argv:
        STOP.touch()
        sys.exit()
    check_setup()
    import uvicorn
    show = "--no-browser" not in sys.argv
    if ready(APP + "/api/status"):
        if show:
            webbrowser.open(APP)
        print("Already running at", APP)
        sys.exit()
    os.environ["BLUEPRINT_OLLAMA_PORT"] = str(PORT)
    STOP.unlink(missing_ok=True)
    process = start_model()
    try:
        check_model()
        if show:
            Timer(1.5, webbrowser.open, args=(APP,)).start()
        server = uvicorn.Server(uvicorn.Config("app:app", host="127.0.0.1", port=8765, access_log=False))
        Thread(target=watch_stop,args=(server,),daemon=True).start()
        server.run()
    finally:
        if process and process.poll() is None:
            process.terminate()
            process.wait(timeout=10)
