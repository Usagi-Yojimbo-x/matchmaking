"""FastAPI server: serves the dashboard page and two JSON endpoints.

GET  /                -> static/index.html (the dashboard)
GET  /api/dashboard   -> metrics and charts, filtered by religion and dating length
POST /api/ask         -> the agent: question in, SQL + result + explanation out
POST /api/verify      -> checks the passcode (wrong guesses are rate-limited per visitor)

Run locally:  uvicorn app.main:app --reload --port 7860
"""

import hmac
import os
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agent
from .analyses import ANALYSES, DATING, RELIGIONS, dashboard

STATIC = Path(__file__).resolve().parent / "static"
PASSCODE = os.getenv("APP_PASSCODE", "")  # if set, AI answers need this code

app = FastAPI(title="Matchmaking Decision Support")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


# Wrong-passcode guesses per visitor, so nobody can script through every combination.
MAX_FAILS, FAIL_WINDOW = 8, 15 * 60  # 8 wrong tries per 15 minutes
_fails: dict[str, list[float]] = {}


def _visitor(request: Request) -> str:
    # Render sits behind a proxy, so the real visitor address is the first one in X-Forwarded-For.
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "?")


def passcode_ok(code: str, request: Request) -> bool:
    """True if no passcode is set or the code matches. Empty codes are not counted as guesses."""
    if not PASSCODE:
        return True
    if not code:
        return False
    who, now = _visitor(request), time.time()
    recent = [t for t in _fails.get(who, []) if now - t < FAIL_WINDOW]
    if len(recent) >= MAX_FAILS:
        raise HTTPException(429, "Too many wrong passcodes. Try again in 15 minutes.")
    if hmac.compare_digest(code.encode(), PASSCODE.encode()):
        _fails.pop(who, None)
        return True
    _fails[who] = recent + [now]
    return False


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health():
    return {"ok": True, "ai_enabled": bool(os.getenv("OPENAI_API_KEY")),
            "passcode_required": bool(PASSCODE), "model": agent.MODELS[0]}


@app.get("/api/dashboard")
def get_dashboard(religion: str = "All", dating: str = "All"):
    if religion not in RELIGIONS or dating not in DATING:
        raise HTTPException(400, "Unknown filter value")
    return dashboard(religion, dating)


class Verify(BaseModel):
    passcode: str = Field(max_length=100)


@app.post("/api/verify")
def verify(body: Verify, request: Request):
    return {"verified": passcode_ok(body.passcode, request)}


class Ask(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    passcode: str = Field("", max_length=100)


@app.post("/api/ask")
def ask(body: Ask, request: Request):
    allow_ai = passcode_ok(body.passcode, request)
    limits = agent.limits_for(body.question)

    ai = agent.ask_ai(body.question) if allow_ai else None
    if ai and not ai["answered"]:
        return {"answered": False, "mode": "ai", "steps": ai["steps"],
                "answer": ai["reason"] or "The database does not hold what this question needs.",
                "warnings": (agent.blocked(body.question) + limits)
                or ["This question is outside what the data can support."]}
    if ai:
        return {**ai, "mode": "ai", "intent": "sql_agent", "warnings": limits + ai["warnings"], "note": None}

    # No passcode, no key, or the agent could not finish: use the prepared analyses.
    refused = agent.blocked(body.question)
    intent = None if refused else agent.route(body.question)
    if intent is None:
        return {
            "answered": False,
            "answer": ("Without the AI agent I can only answer questions my prepared analyses cover: age-band "
                       "matching, dating length, religion, income, which members to recruit, and acquisition "
                       "channels (simulated)."),
            "warnings": (refused + limits) or ["No prepared analysis matches this question."],
            "mode": "template", "steps": [],
        }

    result = ANALYSES[intent]()
    return {
        "answered": True,
        "intent": intent,
        "topic": result["topic"],
        "source": result["source"],
        "title": result["title"],
        "steps": [{"purpose": "Prepared query", "sql": result["sql"], "rows": len(result["rows"])}],
        "rows": result["rows"],
        "chart": result["chart"],
        "answer": result["template"],
        "mode": "template",
        "note": None if allow_ai or not PASSCODE else "Enter the passcode to let the AI agent write its own SQL.",
        "warnings": limits + result["warnings"],
    }
