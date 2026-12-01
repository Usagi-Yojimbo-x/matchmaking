"""FastAPI server: serves the dashboard page and two JSON endpoints.

GET  /                -> static/index.html (the CEO dashboard)
GET  /api/dashboard   -> metrics and charts, filtered by religion and dating length
POST /api/ask         -> the agent: question in, analysis + explanation out

Run locally:  uvicorn app.main:app --reload --port 7860
"""

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agent
from .analyses import ANALYSES, DATING, RELIGIONS, dashboard

STATIC = Path(__file__).resolve().parent / "static"
PASSCODE = os.getenv("APP_PASSCODE", "")  # if set, AI answers need this code

app = FastAPI(title="Matchmaking CEO Decision Support")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health():
    return {"ok": True, "ai_enabled": bool(os.getenv("OPENAI_API_KEY")),
            "passcode_required": bool(PASSCODE), "model": agent.MODEL}


@app.get("/api/dashboard")
def get_dashboard(religion: str = "All", dating: str = "All"):
    if religion not in RELIGIONS or dating not in DATING:
        raise HTTPException(400, "Unknown filter value")
    return dashboard(religion, dating)


class Ask(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    passcode: str = ""


@app.post("/api/ask")
def ask(body: Ask):
    allow_ai = (not PASSCODE) or body.passcode == PASSCODE
    limits = agent.limits_for(body.question)
    refused = agent.blocked(body.question)
    intent = None if refused else agent.route(body.question, allow_ai)

    if intent is None:
        return {
            "answered": False,
            "answer": ("I can only answer questions my analyses cover: age-band matching, dating length, "
                       "religion, income, which members to recruit, and acquisition channels (simulated)."),
            "warnings": (refused + limits) or ["This question is outside what the data can support."],
            "mode": "template",
        }

    result = ANALYSES[intent]()
    answer, mode = agent.explain(body.question, result, allow_ai)
    note = None
    if mode == "template" and not allow_ai and PASSCODE:
        note = "Enter the passcode for an AI-written answer. The numbers below are the same either way."
    return {
        "answered": True,
        "intent": intent,
        "topic": result["topic"],
        "source": result["source"],
        "title": result["title"],
        "sql": result["sql"],
        "rows": result["rows"],
        "chart": result["chart"],
        "answer": answer,
        "mode": mode,
        "note": note,
        "warnings": limits + result["warnings"],
    }
