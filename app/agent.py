"""The CEO agent: question -> predefined analysis -> short explanation.

1. route()   picks one analysis by keywords (free, instant). If no keyword
             matches and an API key is set, the model picks from the list.
2. The analysis runs real SQL on matchmaking.db.
3. explain() sends ONLY the small list of facts (never the dataset) to the
             model and asks for a 3-4 sentence answer. Without a key, or past
             the daily cap, a fixed template answer is used instead.
"""

import os
import re
from datetime import date

from .analyses import ANALYSES

MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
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
    (r"\bjobs?\b|occupation|education|degree|height", "Job, education and height were left out of the database in "
     "PBL #1 because HW#1 found they add almost nothing."),
]

# Topics the data can partly answer: the agent answers but adds a warning.
UNSUPPORTED = [
    (r"divorc|3 years|three years|long.?term|last", "Success has no date or definition in the course data, so "
     "the system cannot measure whether marriages last (PBL #1 proposed status_3yr for this)."),
    (r"\bwhy\b|cause|because", "The data shows associations only. It cannot prove what causes success."),
]

_calls = {"day": date.today(), "count": 0}
_cache: dict[tuple, str] = {}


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


def route(question: str, allow_ai: bool) -> str | None:
    q = question.lower()
    for intent, pattern in KEYWORDS:
        if re.search(pattern, q):
            return intent
    client = _client() if allow_ai and _budget_ok() else None
    if client is None:
        return None
    try:
        _spend()
        resp = client.chat.completions.create(
            model=MODEL, max_tokens=5, temperature=0,
            messages=[{"role": "system", "content":
                       "Classify a matchmaking CEO's question. Reply with one word only: "
                       "age_band, dating, religion, income, segment, channel, or none."},
                      {"role": "user", "content": question[:300]}],
        )
        word = resp.choices[0].message.content.strip().lower()
        return word if word in ANALYSES else None
    except Exception:
        return None


def blocked(question: str) -> list[str]:
    q = question.lower()
    return [msg for pattern, msg in BLOCKED if re.search(pattern, q)]


def limits_for(question: str) -> list[str]:
    q = question.lower()
    return [msg for pattern, msg in UNSUPPORTED if re.search(pattern, q)]


def explain(question: str, result: dict, allow_ai: bool) -> tuple[str, str]:
    """Return (answer_text, mode) where mode is 'ai' or 'template'."""
    key = (result["intent"], question.strip().lower())
    if key in _cache:
        return _cache[key], "ai"
    client = _client() if allow_ai and _budget_ok() else None
    if client is None:
        return result["template"], "template"

    source = ("SIMULATED demonstration data, not real company records"
              if result["source"] == "simulated" else
              "the actual course dataset of married couples (real course data, NOT simulated)")
    facts = "\n".join(f"- {f}" for f in result["facts"])
    # The limits computed in code go to the model too, so its recommendation cannot ignore them.
    limits = "\n".join(f"- {w}" for w in result["warnings"])
    try:
        _spend()
        resp = client.chat.completions.create(
            model=MODEL, max_tokens=200, temperature=0.2,
            messages=[
                {"role": "system", "content":
                 "You are an MIS analyst advising the CEO of a matchmaking firm. Use ONLY the facts given; "
                 "never invent numbers. Write 3 short sentences in plain English: (1) the answer with the key "
                 "number, (2) one concrete business recommendation, (3) one caveat taken from the limits. "
                 "Write one short paragraph with no numbering. "
                 "Rules: call the data 'simulated' only if the data source says SIMULATED; if it does, "
                 "start the first sentence with 'In the simulated data'. "
                 "'In the age band' means husband aged 39 or under AND wife aged 36 or under; always state both limits. "
                 "If a pattern holds only for one group (for example in-band couples), say so in the recommendation. "
                 "Never recommend targeting a group the facts show doing worse."},
                {"role": "user", "content":
                 f"CEO question: {question[:300]}\nAnalysis: {result['title']}\nData source: {source}\n"
                 f"Facts:\n{facts}\nLimits:\n{limits}"},
            ],
        )
        text = resp.choices[0].message.content.strip()
        _cache[key] = text
        return text, "ai"
    except Exception:
        return result["template"], "template"
