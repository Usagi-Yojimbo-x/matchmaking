---
title: Matchmaking CEO Dashboard
emoji: 💍
colorFrom: blue
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
short_description: PBL 2 decision-support dashboard and data agent
---

# Matchmaking CEO Dashboard and Data Agent (PBL #2)

A small decision-support tool for the matchmaking firm's CEO. It has a dashboard
with metrics, charts and filters, and an agent that answers questions in plain
English by running prepared SQL analyses on the data.

## What's inside

| File | What it does |
|---|---|
| `build_db.py` | Loads `data/Marriage_Data.xlsx` into SQLite (`couples`) and adds the **simulated** `sim_channels` and `sim_members` tables from the PBL #1 design |
| `app/analyses.py` | The SQL analyses, plus warnings worked out in code (synthetic data, selection bias, small samples, correlation) |
| `app/agent.py` | Matches a question to an analysis and asks the OpenAI model to explain only those numbers. Falls back to a fixed template when no key is set |
| `app/main.py` | FastAPI server: `/`, `/api/dashboard`, `/api/ask`, `/api/health` |
| `app/static/index.html` | The dashboard page (Chart.js) |
| `Dockerfile` | Recipe for building the app image (explained below) |

### Real vs simulated data
- **Course data:** `couples`, the 4,051 couples from HW#1. The file's own notes say it is synthetic classroom data.
- **Simulated:** `sim_channels` and `sim_members`, invented with a fixed random seed because the firm never recorded acquisition channels. Every simulated chart and answer is labeled in purple.

## Run it

### Option A: Docker (same as Hugging Face)
```bash
docker build -t matchmaking-ceo .
docker run --rm -p 7860:7860 --env-file .env matchmaking-ceo
# open http://localhost:7860
```
Copy `.env.example` to `.env` and add your key first. Without a key, the app
still works and gives template answers.

### Option B: plain Python
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python build_db.py
uvicorn app.main:app --reload --port 7860
```

## Settings (environment variables)

| Variable | Purpose |
|---|---|
| `OPENAI_API_KEY` | Your course key. Put it in Hugging Face **Settings → Secrets**, never in code |
| `OPENAI_MODEL` | Default `gpt-4o-mini` |
| `APP_PASSCODE` | If set, AI-written answers need this code; others get the template answer (protects your $10) |
| `MAX_AI_CALLS_PER_DAY` | Daily cap on model calls, default 60 |

## Docker in 5 ideas
1. **Image vs container.** The `Dockerfile` is a recipe. `docker build` turns it into an *image* (a frozen snapshot of Linux, Python, the libraries and the app). `docker run` starts a *container*, a running copy of that image.
2. **`FROM python:3.12-slim`.** Starts from an official image that already has Python, so you don't install it yourself.
3. **Layers and caching.** Each line is a layer. `requirements.txt` is copied and installed *before* the code, so changing the code doesn't reinstall every library.
4. **Build time vs run time.** `RUN python build_db.py` happens once while the image is built, so the database is baked in. `CMD` runs each time a container starts.
5. **Ports.** The app listens on 7860 inside the container. `-p 7860:7860` connects your Mac's port 7860 to it. Hugging Face expects 7860 (`app_port` above).
