# Getting started with DocBrain

A step-by-step guide to running DocBrain on your own computer: clone, start, add files, ask questions, connect Claude. Allow about 10 minutes the first time (most of it is downloading packages).

---

## 1. What you need

| Needed | Version | Check it | Get it |
|---|---|---|---|
| Git | any | `git --version` | https://git-scm.com/downloads |
| Python | 3.10 or newer | `python --version` (Windows: `py --version`) | https://www.python.org/downloads/ (on Windows tick **Add python.exe to PATH**) |
| Node.js | 20 or newer (includes npm) | `node --version` | https://nodejs.org |

Optional: a free OpenRouter key for written AI answers (step 5), `ffmpeg` for audio and video files (step 7), Docker if you prefer containers (step 8).

---

## 2. Get the code and start it

```
git clone https://github.com/vatsalpatil/DocBrain.git
cd DocBrain/docbrain
python run.py
```

On Windows, if `python` is not found, use `py run.py`.

What `run.py` does for you, in order:
1. creates a private Python environment in `docbrain/.venv`
2. installs the backend packages (first run only)
3. installs the website packages (first run only)
4. starts the **backend** on http://localhost:8000 and the **website** on http://localhost:5173
5. opens your browser

When you see **"DocBrain is running"**, the app is ready. Keep that terminal open. Press **Ctrl+C** in it to stop everything.

The next start takes a few seconds, because nothing is reinstalled unless `requirements.txt` or `package-lock.json` changed.

---

## 3. First look (2 minutes)

1. Open **http://localhost:5173**.
2. Go to **Data sources**, create a folder if you like, and drop in a few files (PDF, Word, Excel/CSV, PowerPoint, text, JSON, images, audio, video; up to 50 MB each). You can also drop files straight into the chat.
3. Go to **Chat** and ask something about them. You will see the steps it takes, then the answer with source badges.

No account is needed, and no key either to begin with: without an AI key, chat shows the best matching passages from your files.

---

## 4. Other ways to start it

| I want to... | Do this |
|---|---|
| Use a single port with the built website | `python run.py --prod`, then open http://localhost:8000 |
| Press **Run (play)** in VS Code | Open `docbrain/backend/app/main.py` and press the play button. It starts the API at http://localhost:8000 (and serves the website if `frontend/dist` exists). Or pick a configuration in **Run and Debug**: "DocBrain: everything (run.py)". Open the **repository root** folder in VS Code so the launch file is found |
| Start the two parts yourself | Terminal 1: `cd docbrain/backend`, `python -m venv ../.venv`, activate it, `pip install -r requirements.txt`, `uvicorn app.main:app --port 8000`. Terminal 2: `cd docbrain/frontend`, `npm install`, `npm run dev` |
| Use Docker | `cd docbrain` then `docker compose up --build`, open http://localhost:8000 |
| Use other ports | `python run.py --port 8100 --web-port 5300` |
| Start without opening a browser | `python run.py --no-browser` |
| Skip the install check (faster, offline) | `python run.py --skip-install` |

---

## 5. Turn on AI answers (free)

1. Create a key at https://openrouter.ai/keys (free models are available).
2. In the app open **Settings > API keys**, paste it, and save. Add more keys if you like: when one hits its limit DocBrain switches to the next one automatically.

Or set it before starting: `OPENROUTER_API_KEY=sk-or-...` (Windows PowerShell: `$env:OPENROUTER_API_KEY="sk-or-..."`).

By default DocBrain picks free, efficient models. You can see usage in **Settings > Usage**.

---

## 6. Use it from Claude (MCP)

DocBrain can act as a tool server for Claude Code, Claude Desktop and other MCP apps.

```
python run.py --mcp-config
```

This prints commands with the correct paths for your computer. The two common ones:

- **Claude Code, with DocBrain running:** `claude mcp add --transport http docbrain http://localhost:8000/mcp`
- **Claude Code, without a server running:** `claude mcp add docbrain -- "<path to docbrain/.venv python>" "<path to docbrain/backend/mcp_server.py>"` (the command above prints it ready to paste)
- **Claude Desktop:** paste the JSON that `--mcp-config` prints into `claude_desktop_config.json`, then restart Claude Desktop.

Then try: *"Search my DocBrain for the quarterly revenue"* or *"Ask DocBrain who founded the company"*. Check the connection in Claude Code with `/mcp`.

Tools: `list_folders`, `list_documents`, `search_documents`, `read_document`, `ask_documents`, `document_insights`, `search_memory`, `web_search`, `ingest_file`. Only `ask_documents` needs an OpenRouter key.

---

## 7. Good to know

- **Web search:** click the globe button beside the chat box, or say "search the web for ...".
- **Audio and video files** are turned into text with a local speech model. The first one downloads the model (about 150 MB). Hindi and Gujarati use a larger model (about 460 MB, downloaded the first time you use the **Voice Lab**), and its "High accuracy" switch a still larger one (about 1.5 GB). The Voice Lab also shows the tone of voice. Having `ffmpeg` installed helps: https://ffmpeg.org/download.html.
- **Where your data lives:** in `docbrain/backend/` (`docbrain.db`, `uploads/`, `settings.json`). Back up that folder to keep it. It is not uploaded to git.
- **Privacy:** your files stay on your computer. Only your question and the matching snippets go to the AI service, and the web is searched only when you ask.
- **Sample data:** `docbrain/samples/` has a Hari Krishna Exports knowledge base and a bulk sales data generator. Load the knowledge base with `python samples/make_hk_kb.py --upload` while the app is running.
- **Sharing it with others or hosting it:** set `DOCBRAIN_PASSWORD` to require a sign-in page. See "Hosting it for other people" in [README.md](README.md).

---

## 8. Problems and fixes

| What you see | Fix |
|---|---|
| `python: command not found` or the Microsoft Store opens | Install Python from python.org with "Add to PATH", or run `py run.py` |
| `Python 3.10 or newer is needed` | Install a newer Python; `python --version` should show 3.10+ |
| `Node.js 20+ is needed` | Install Node from nodejs.org, then open a **new** terminal |
| `Port 8000 (or 5173) already in use` / `It did not start in time` | Stop the other program, or use `python run.py --port 8100 --web-port 5300` |
| Install fails on `av` or `faster-whisper` | Update pip (`python -m pip install -U pip`) and run `python run.py` again. These only matter for audio and video |
| Page opens but chat says no key | Add a key in Settings > API keys (step 5), or keep using it without AI (best matches only) |
| Browser microphone button does nothing | Allow the microphone for localhost in your browser. Brave blocks the browser speech service, so DocBrain uses its own local speech model instead |
| Blank page or old look after an update | Hard refresh: **Ctrl+Shift+R** |
| Want to start fresh | Stop DocBrain, delete `backend/docbrain.db`, `backend/uploads/` and `backend/settings.json`, start again |
| Update to the latest version | `git pull`, then `python run.py` (it reinstalls only what changed) |

Still stuck? Run `python run.py` and read the lines starting with `api |` (backend) and `web |` (website): the error is almost always printed there.

---

## 9. Run the tests (optional)

```
cd docbrain/backend
../.venv/bin/python -m pytest -q        # Windows: ..\.venv\Scripts\python -m pytest -q
```
