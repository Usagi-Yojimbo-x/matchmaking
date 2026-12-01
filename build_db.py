"""Build matchmaking.db (SQLite) for the PBL #2 prototype.

Two kinds of data go in, and every table says which kind it is:

  couples       COURSE DATA - the 4,051 couples from Marriage_Data.xlsx (HW#1).
                The file's own notes call it synthetic classroom data.
  sim_channels  SIMULATED - acquisition channels and cost per sign-up
  sim_members   SIMULATED - sign-ups by channel, gender and age

The simulated tables follow the Channels / Members design from PBL #1.
The firm never collected these fields, so they are invented here only to
show how the dashboard would work once the data exists.

Run:  python build_db.py
"""

import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "matchmaking.db"
XLSX_PATH = ROOT / "data" / "Marriage_Data.xlsx"

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE couples (
    couple_id        INTEGER PRIMARY KEY,
    husband_age      INTEGER NOT NULL,
    wife_age         INTEGER NOT NULL,
    husband_income_m REAL    NOT NULL,   -- annual income, millions of won
    wife_income_m    REAL    NOT NULL,
    religion         TEXT    NOT NULL CHECK (religion IN ('Same', 'Mixed', 'None')),
    months_dating    REAL    NOT NULL,
    success          INTEGER NOT NULL CHECK (success IN (0, 1)),
    source           TEXT    NOT NULL DEFAULT 'course dataset (synthetic)'
);

CREATE TABLE sim_channels (
    channel_id        INTEGER PRIMARY KEY,
    channel_name      TEXT    NOT NULL UNIQUE,
    cost_per_signup_k INTEGER NOT NULL,          -- thousands of won
    is_simulated      INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE sim_members (
    member_id     INTEGER PRIMARY KEY,
    channel_id    INTEGER NOT NULL REFERENCES sim_channels(channel_id),
    gender        TEXT    NOT NULL CHECK (gender IN ('M', 'F')),
    age           INTEGER NOT NULL,
    join_date     TEXT    NOT NULL,
    member_status TEXT    NOT NULL,
    is_simulated  INTEGER NOT NULL DEFAULT 1
);
"""

# name, cost per sign-up (k won), sign-ups, share women, mean age women, mean age men
SIM_CHANNELS = [
    ("Member referral",        30, 140, 0.55, 32, 35),
    ("Instagram ads",          45, 220, 0.62, 31, 34),
    ("Naver search ads",       60, 180, 0.45, 35, 38),
    ("Wedding fairs",          90,  90, 0.50, 37, 40),
    ("Corporate partnerships", 50, 120, 0.38, 34, 37),
]


def load_couples() -> pd.DataFrame:
    # keep_default_na=False stops pandas from turning the label "None"
    # (neither partner religious) into a missing value.
    df = pd.read_excel(XLSX_PATH, sheet_name="Data", keep_default_na=False)
    return pd.DataFrame({
        "husband_age": df["AgeM"].astype(int),
        "wife_age": df["AgeF"].astype(int),
        "husband_income_m": (df["IncomeM"] / 1_000_000).round(1),
        "wife_income_m": (df["IncomeF"] / 1_000_000).round(1),
        "religion": df["Religion"].astype(str).str.strip(),
        "months_dating": df["DateMth"].astype(float),
        "success": df["Success"].astype(int),
    })


def simulate_members(rng: random.Random):
    rows, member_id = [], 1
    start = date(2026, 1, 1)
    for channel_id, (_, _, n, share_f, age_f, age_m) in enumerate(SIM_CHANNELS, start=1):
        for _ in range(n):
            female = rng.random() < share_f
            age = round(rng.gauss(age_f if female else age_m, 3.5))
            age = max(26 if female else 28, min(age, 45))
            joined = start + timedelta(days=rng.randrange(0, 300))
            status = rng.choices(["active", "dating", "inactive"], [0.7, 0.15, 0.15])[0]
            rows.append((member_id, channel_id, "F" if female else "M", age,
                         joined.isoformat(), status))
            member_id += 1
    return rows


def build() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()
    couples = load_couples()
    rng = random.Random(2026)  # fixed seed: same simulated data every build

    with sqlite3.connect(DB_PATH) as con:
        con.executescript(SCHEMA)
        couples.to_sql("couples", con, if_exists="append", index=False)
        con.executemany(
            "INSERT INTO sim_channels (channel_id, channel_name, cost_per_signup_k) VALUES (?, ?, ?)",
            [(i, c[0], c[1]) for i, c in enumerate(SIM_CHANNELS, start=1)],
        )
        con.executemany(
            "INSERT INTO sim_members (member_id, channel_id, gender, age, join_date, member_status) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            simulate_members(rng),
        )
        counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                  for t in ("couples", "sim_channels", "sim_members")}
    print(f"Built {DB_PATH.name}: {counts}")


if __name__ == "__main__":
    build()
