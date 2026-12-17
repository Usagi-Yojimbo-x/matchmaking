# Matchmaking: Decision-Support Dashboard and Data Agent (PBL #2)

**Live:** https://matchmaking-ceo.onrender.com (free tier: the first visit after ~15 idle minutes takes about a minute to wake up)

A small decision-support tool for a matchmaking firm's management. It has a
dashboard with metrics, charts and filters, and an agent that answers questions
in plain English by writing and running its own SQL on the data. Works on desktop
and phone screens.

## What's inside

| File | What it does |
|---|---|
| `build_db.py` | Loads `data/Marriage_Data.xlsx` into SQLite (`couples`) and adds the **simulated** `sim_channels` and `sim_members` tables from the PBL #1 design |
| `app/analyses.py` | The dashboard's SQL and the prepared analyses, plus warnings worked out in code (synthetic data, selection bias, small samples, correlation) |
| `app/sql_agent.py` | The SQL agent. The model writes a query, reads the rows or the error, and repeats until it can answer. Code enforces read-only access, time and row limits, sends back misleading queries (gaps between groups, hidden age cutoffs), and checks the course/simulated label, and that every number in the answer came from a query |
| `app/agent.py` | Runs the SQL agent when there is a key and passcode. Otherwise matches the question to a prepared analysis and shows its fixed text |
| `tests/` | Safety and loop tests with a stand-in model: `python -m unittest discover tests` (needs `httpx`). `tests/live_check.py` asks a running site real questions and checks the answers |
| `app/main.py` | FastAPI server: `/`, `/api/dashboard`, `/api/ask`, `/api/health` |
| `app/static/index.html` | The dashboard page (Chart.js), with a phone layout below 700 px |
| `Dockerfile` | Recipe for building the app image (explained below) |
| `figures/` | Static report charts made with figed (not part of the app image) |

### Real vs simulated data
- **Course data:** `couples`, the 4,051 couples from HW#1. The file's own notes say it is synthetic classroom data.
- **Simulated:** `sim_channels` and `sim_members`, invented with a fixed random seed because the firm never recorded acquisition channels. Every simulated chart and answer is labeled in purple.

## Run it on your computer

### Option A: Docker (same as the live site)
```bash
docker build -t matchmaking .
docker run --rm -p 7860:7860 --env-file .env matchmaking
# open http://localhost:7860
```
Copy `.env.example` to `.env` and add your key first. Without a key (or without
`--env-file .env`), the app still works and gives template answers.

### Option B: plain Python
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python build_db.py
uvicorn app.main:app --reload --port 7860
```

## Deploy (Render)

The live site runs on [Render](https://render.com)'s free tier, built from this
GitHub repo with the same `Dockerfile`.

- **First setup:** Render → New → Web Service → pick this repo → Runtime **Docker**, Instance **Free**, Health Check Path `/api/health`.
- **Updates:** `git push` to `main`. Render rebuilds the image and swaps in the new container by itself. Build and run logs are in the service's **Logs** tab.
- **Secrets:** add them in Render → **Environment**, never in the code. Set `APP_PASSCODE` *before* `OPENAI_API_KEY`, because the site is public.
- **Port:** Render passes the port in the `PORT` environment variable. The Dockerfile's `CMD` uses `${PORT:-7860}`, so it also runs on 7860 locally.

(The first plan was a Hugging Face Space, but Docker Spaces there now need a paid PRO account.)

## Settings (environment variables)

| Variable | Purpose |
|---|---|
| `OPENAI_API_KEY` | Your course key. Put it in Render → Environment (or your local `.env`), never in code |
| `OPENAI_MODEL` | Optional. Default `gpt-4.1`, falling back to `gpt-4.1-mini` and `gpt-4o-mini` if the key has no access |
| `APP_PASSCODE` | If set, AI-written answers need this code; others get the template answer (protects your $10) |
| `MAX_AI_CALLS_PER_DAY` | Daily cap on questions sent to the AI agent, default 60 (each uses about 2 to 8 model calls). Resets when the container restarts |

## Docker in 5 ideas
1. **Image vs container.** The `Dockerfile` is a recipe. `docker build` turns it into an *image* (a frozen snapshot of Linux, Python, the libraries and the app). `docker run` starts a *container*, a running copy of that image. Deleting a container (`docker rm`) throws away anything written inside it, so the database is baked into the image instead.
2. **`FROM python:3.12-slim`.** Starts from an official image that already has Python, so you don't install it yourself.
3. **Layers and caching.** Each line is a layer. `requirements.txt` is copied and installed *before* the code, so changing the code doesn't reinstall every library.
4. **Build time vs run time.** `RUN python build_db.py` happens once while the image is built. `CMD` runs each time a container starts. Settings and secrets arrive at run time as environment variables (`-e`, `--env-file`, or the host's settings page), so the same image works everywhere and never contains your key.
5. **Ports.** The app listens on port 7860 inside the container (or whatever `PORT` says). `-p 7860:7860` connects your computer's port 7860 to it.
