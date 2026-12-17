"""The CEO agent: picks how to answer a question.

With an API key and the passcode:  sql_agent.run() - the model writes and runs its own SQL.
Without them, or if that fails:    route() picks a prepared analysis by keywords and its fixed
                                   template text is shown. No model is called.
"""

import logging
import os
import re
from datetime import date

from . import sql_agent

log = logging.getLogger("uvicorn.error")

# Tried in order: the next one is used only if the key has no access to the one before.
MODELS = [os.environ["OPENAI_MODEL"]] if os.getenv("OPENAI_MODEL") else ["gpt-4.1", "gpt-4.1-mini", "gpt-4o-mini"]
DAILY_CAP = int(os.getenv("MAX_AI_CALLS_PER_DAY", "60"))

# Order matters: the first group with a match wins.
KEYWORDS = [
    ("channel",  r"channel|advertis|\bads?\b|budget|spend|marketing cost|referral|instagram|naver|fair|cost per"),
    ("segment",  r"recruit|acquir|attract|target|sign.?up|new member|which members should|short side|supply|shortage"),
    ("dating",   r"dating|courtship|how long|months|engag|wait"),
    ("religion", r"religio|faith|church"),
    ("income",   r"income|salary|earn|rich|money"),
    ("age_band", r"\bage|older|younger|band|cutoff|pair|match|introduc|success|improv"),
]

# Topics the data cannot answer at all: the agent refuses instead of guessing.
BLOCKED = [
    (r"profit|revenue|\bfees?\b|price|roi\b", "The database has no fees or revenue, so it cannot say what is profitable."),
    (r"\bjobs?\b|occupation|profession(?!al)|career|doctor|lawyer|nurse|teacher|engineer|education|degree|height|\btall", "Job, education and height were left out of the database in "
     "PBL #1 because HW#1 found they add almost nothing."),
]

# Topics the data can partly answer: the agent answers but adds a warning.
UNSUPPORTED = [
    (r"divorc|3 years|three years|long.?term|last", "Success has no date or definition in the course data, so "
     "the system cannot measure whether marriages last (PBL #1 proposed status_3yr for this)."),
    (r"\bwhy\b|cause|because", "The data shows associations only. It cannot prove what causes success."),
]

_calls = {"day": date.today(), "count": 0}
_cache: dict[str, dict] = {}


def _client():
    key = os.getenv("OPENAI_API_KEY")
    if not key:
        return None
    from openai import OpenAI
    return OpenAI(api_key=key)


def _budget_ok() -> bool:
    if _calls["day"] != date.today():
        _calls.update(day=date.today(), count=0)
    return _calls["count"] < DAILY_CAP


def _spend() -> None:
    _calls["count"] += 1


def ask_ai(question: str) -> dict | None:
    """Let the SQL agent answer. None means: use the prepared analyses instead."""
    key = " ".join(question.lower().split())
    if key in _cache:
        return _cache[key]
    client = _client() if _budget_ok() else None
    if client is None:
        return None
    _spend()  # one question counts once, however many queries the agent needs
    missing = " ".join(blocked(question))
    topic = None if missing else route(question)
    try:
        while True:
            try:
                result = sql_agent.run(client, MODELS[0], question, topic, missing)
                break
            except Exception as e:
                if getattr(e, "status_code", None) not in (403, 404) or len(MODELS) == 1:
                    raise
                log.warning("No access to %s, trying the next model", MODELS.pop(0))
    except Exception as e:  # network, quota, bad key: the prepared analyses still work
        log.warning("SQL agent failed: %s", type(e).__name__)
        return None
    if result is not None:
        if len(_cache) >= 200:
            _cache.clear()
        _cache[key] = result
    return result


def route(question: str) -> str | None:
    q = question.lower()
    return next((intent for intent, pattern in KEYWORDS if re.search(pattern, q)), None)


def blocked(question: str) -> list[str]:
    q = question.lower()
    return [msg for pattern, msg in BLOCKED if re.search(pattern, q)]


def limits_for(question: str) -> list[str]:
    q = question.lower()
    return [msg for pattern, msg in UNSUPPORTED if re.search(pattern, q)]
