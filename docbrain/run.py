#!/usr/bin/env python3
"""Start DocBrain on your own computer with one command.

    python run.py                # set up if needed, then start the backend (8000) and the website (5173)
    python run.py --prod         # build the website once and serve everything from one port (8000)
    python run.py --mcp-config   # print the ready-to-paste MCP settings for Claude Code / Claude Desktop
    python run.py --help

First run installs the Python and Node packages (a few minutes). Needs Python 3.10+ and Node.js 20+ (https://nodejs.org).
Only the standard library is used here, so nothing has to be installed before running this file.
"""
import argparse
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
BACK, FRONT = os.path.join(ROOT, "backend"), os.path.join(ROOT, "frontend")
VENV = os.path.join(ROOT, ".venv")
WIN = os.name == "nt"
PY = os.path.join(VENV, "Scripts" if WIN else "bin", "python.exe" if WIN else "python")


def say(msg: str):
    print(f"\033[1;36m[docbrain]\033[0m {msg}", flush=True)


def die(msg: str):
    print(f"\033[1;31m[docbrain] {msg}\033[0m", file=sys.stderr)
    sys.exit(1)


def run(cmd, cwd=None, **kw):
    r = subprocess.run(cmd, cwd=cwd, **kw)
    if r.returncode:
        die(f"Command failed ({r.returncode}): {' '.join(map(str, cmd))}")


def digest(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def stamp_ok(stamp: str, value: str) -> bool:
    try:
        with open(stamp, encoding="utf-8") as f:
            return f.read() == value
    except OSError:
        return False


def write_stamp(stamp: str, value: str):
    os.makedirs(os.path.dirname(stamp), exist_ok=True)
    with open(stamp, "w", encoding="utf-8") as f:
        f.write(value)


def setup_python():
    if sys.version_info < (3, 10):
        die(f"Python 3.10 or newer is needed (this is {sys.version.split()[0]}). Get it from https://www.python.org/downloads/")
    if not os.path.exists(PY):
        say("Creating a private Python environment (.venv) ...")
        run([sys.executable, "-m", "venv", VENV])
    req = os.path.join(BACK, "requirements.txt")
    stamp = os.path.join(VENV, ".requirements.sha")
    if not stamp_ok(stamp, digest(req)):
        say("Installing Python packages (first run takes a few minutes) ...")
        run([PY, "-m", "pip", "install", "--disable-pip-version-check", "-q", "--upgrade", "pip"])
        run([PY, "-m", "pip", "install", "--disable-pip-version-check", "-r", req])
        write_stamp(stamp, digest(req))


def node_tools():
    npm = shutil.which("npm")
    if not npm or not shutil.which("node"):
        die("Node.js 20+ is needed for the website. Install it from https://nodejs.org and run this again.")
    return npm


def setup_node(npm: str):
    lock = os.path.join(FRONT, "package-lock.json")
    stamp = os.path.join(FRONT, "node_modules", ".install.sha")
    if not os.path.isdir(os.path.join(FRONT, "node_modules")) or not stamp_ok(stamp, digest(lock)):
        say("Installing website packages ...")
        run([npm, "ci" if os.path.exists(lock) else "install", "--no-audit", "--no-fund"], cwd=FRONT)
        write_stamp(stamp, digest(lock))


def kill_tree(p: subprocess.Popen):
    if p.poll() is not None:
        return
    if WIN:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        p.terminate()


def wait_http(url: str, seconds: int = 90) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        try:
            urllib.request.urlopen(url, timeout=2).read(1)
            return True
        except Exception:
            time.sleep(0.7)
    return False


def pipe(p: subprocess.Popen, tag: str):
    for line in iter(p.stdout.readline, ""):
        if line.strip():
            print(f"  {tag} | {line.rstrip()}", flush=True)


def mcp_config(port: int):
    cmd = os.path.join(BACK, "mcp_server.py")
    print("\nClaude Code (stdio, runs on your computer):\n")
    print(f'  claude mcp add docbrain -- "{PY}" "{cmd}"\n')
    print("Claude Code (talks to the running server over HTTP; start DocBrain first):\n")
    print(f"  claude mcp add --transport http docbrain http://localhost:{port}/mcp\n")
    print("Claude Desktop (add to claude_desktop_config.json, then restart it):\n")
    print(json.dumps({"mcpServers": {"docbrain": {"command": PY, "args": [cmd]}}}, indent=2))
    print("\nTools: list_folders, list_documents, search_documents, read_document, ask_documents, document_insights, search_memory, web_search, ingest_file")
    print("ask_documents needs an OpenRouter key (Settings > API keys in the app, or the OPENROUTER_API_KEY environment variable); the others work without one.\n")


def main():
    ap = argparse.ArgumentParser(description="Set up and start DocBrain locally.")
    ap.add_argument("--prod", action="store_true", help="build the website and serve it with the API on one port")
    ap.add_argument("--port", type=int, default=8000, help="backend port (default 8000)")
    ap.add_argument("--web-port", type=int, default=5173, help="website dev-server port (default 5173)")
    ap.add_argument("--no-browser", action="store_true", help="do not open the browser")
    ap.add_argument("--skip-install", action="store_true", help="do not check or install packages")
    ap.add_argument("--mcp-config", action="store_true", help="print MCP settings and exit")
    a = ap.parse_args()

    if not a.skip_install:
        setup_python()
    elif not os.path.exists(PY):
        die("No .venv yet: run once without --skip-install.")
    if a.mcp_config:
        return mcp_config(a.port)

    npm = node_tools()
    if not a.skip_install:
        setup_node(npm)

    env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}
    procs: list[tuple[subprocess.Popen, str]] = []
    if a.prod:
        say("Building the website ...")
        run([npm, "run", "build"], cwd=FRONT)
        env["DOCBRAIN_STATIC"] = os.path.join(FRONT, "dist")
    back = subprocess.Popen([PY, "-m", "uvicorn", "app.main:app", "--port", str(a.port)], cwd=BACK, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    procs.append((back, "api "))
    if not a.prod:
        env2 = {**env, "DOCBRAIN_API": f"http://localhost:{a.port}"}
        front = subprocess.Popen([npm, "run", "dev", "--", "--port", str(a.web_port), "--strictPort"], cwd=FRONT, env=env2, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        procs.append((front, "web "))
    for p, tag in procs:
        threading.Thread(target=pipe, args=(p, tag), daemon=True).start()

    def stop(*_):
        say("Stopping ...")
        for p, _t in procs:
            kill_tree(p)
        sys.exit(0)

    signal.signal(signal.SIGINT, stop)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, stop)

    app_url = f"http://localhost:{a.port if a.prod else a.web_port}"
    say("Starting ...")
    if not wait_http(f"http://localhost:{a.port}/api/settings") or (not a.prod and not wait_http(app_url)):
        for p, _t in procs:
            kill_tree(p)
        die("It did not start in time. Read the messages above (port already in use? try --port / --web-port).")
    print(f"""
  \033[1;32mDocBrain is running\033[0m
    Open the app:   {app_url}
    API and MCP:    http://localhost:{a.port}   (MCP over HTTP: http://localhost:{a.port}/mcp)
    Stop:           press Ctrl+C

  Next:  1. add your own files in the Data sources tab
         2. for AI answers add a free OpenRouter key in Settings > API keys (https://openrouter.ai/keys); without one you still get the best matching passages
         3. to use it from Claude Code or Claude Desktop run:  python run.py --mcp-config
""", flush=True)
    if not a.no_browser:
        webbrowser.open(app_url)
    try:
        while all(p.poll() is None for p, _t in procs):
            time.sleep(1)
        for p, t in procs:
            if p.poll() is not None:
                say(f"The {t.strip()} process stopped (exit {p.returncode}).")
    finally:
        for p, _t in procs:
            kill_tree(p)


if __name__ == "__main__":
    main()
