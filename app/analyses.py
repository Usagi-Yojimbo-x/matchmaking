"""Predefined SQL analyses used by the dashboard and the agent.

Every analysis returns the SQL it ran, the rows, a chart, plain facts for
the model to explain, and warnings that are computed here, not left to AI.
"""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "matchmaking.db"

SMALL_N = 30  # groups smaller than this get a sample-size warning

COURSE_NOTE = ("Course dataset (4,051 couples). Its own notes say it is synthetic classroom data, "
               "so read the rates as patterns, not real-world estimates.")
SELECTION_NOTE = ("Only couples who married are recorded. Members who were introduced but never "
                  "married are missing, so this is not an introduction-to-marriage rate.")
SIM_NOTE = ("SIMULATED DATA: the firm never recorded channels or sign-ups (a PBL #1 information "
            "requirement), so these numbers were invented to show how the analysis would work. "
            "Do not base a real budget on them.")
CORRELATION_NOTE = "This shows association, not cause."

IN_BAND = "husband_age <= 39 AND wife_age <= 36"  # HW#1 finding

RELIGIONS = ("All", "Same", "Mixed", "None")
DATING = {
    "All": None,
    "0-6": "months_dating <= 6",
    "6-12": "months_dating > 6 AND months_dating <= 12",
    "12+": "months_dating > 12",
}


def query(sql: str, params: tuple = ()) -> list[dict]:
    with sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True) as con:
        con.row_factory = sqlite3.Row
        return [dict(r) for r in con.execute(sql, params)]


def _where(religion: str = "All", dating: str = "All") -> tuple[str, tuple]:
    clauses, params = [], []
    if religion in RELIGIONS and religion != "All":
        clauses.append("religion = ?")
        params.append(religion)
    if DATING.get(dating):
        clauses.append(DATING[dating])
    return ("WHERE " + " AND ".join(clauses)) if clauses else "", tuple(params)


def _small_groups(rows, label_key, n_key="n", unit="couples"):
    small = [str(r[label_key]) for r in rows if r[n_key] < SMALL_N]
    if small:
        return [f"Small sample (fewer than {SMALL_N} {unit}): {', '.join(small)}. Treat these results with caution."]
    return []


# ---------------------------------------------------------------- dashboard

def dashboard(religion: str = "All", dating: str = "All") -> dict:
    where, params = _where(religion, dating)
    band_where = (where + " AND " if where else "WHERE ") + IN_BAND
    out_where = (where + " AND " if where else "WHERE ") + f"NOT ({IN_BAND})"

    total = query(f"SELECT COUNT(*) n, ROUND(AVG(success) * 100, 1) rate FROM couples {where}", params)[0]
    band = query(f"SELECT COUNT(*) n, ROUND(AVG(success) * 100, 1) rate FROM couples {band_where}", params)[0]
    outside = query(f"SELECT COUNT(*) n, ROUND(AVG(success) * 100, 1) rate FROM couples {out_where}", params)[0]
    supply = query(
        f"SELECT SUM(wife_age <= 36) women, SUM(husband_age <= 39) men FROM couples {where}", params)[0]

    by_wife = query(f"""SELECT wife_age AS age, COUNT(*) AS n, ROUND(AVG(success) * 100, 1) AS rate
                       FROM couples {where} GROUP BY wife_age ORDER BY wife_age""", params)
    by_husband = query(f"""SELECT husband_age AS age, COUNT(*) AS n, ROUND(AVG(success) * 100, 1) AS rate
                          FROM couples {where} GROUP BY husband_age ORDER BY husband_age""", params)

    by_month = dating_by_month(religion)  # ignores the dating filter so the whole curve stays visible

    channels = channel_costs()["rows"]

    warnings = [COURSE_NOTE]
    if total["n"] and total["n"] < SMALL_N:
        warnings.append(f"Only {total['n']} couples match this filter, too few to trust the rates.")

    return {
        "filters": {"religion": religion, "dating": dating},
        "metrics": {
            "couples": total["n"],
            "success_rate": total["rate"],
            "in_band_rate": band["rate"], "in_band_n": band["n"],
            "outside_rate": outside["rate"], "outside_n": outside["n"],
            "women_in_band": supply["women"] or 0, "men_in_band": supply["men"] or 0,
        },
        "by_wife_age": by_wife,
        "by_husband_age": by_husband,
        "by_month": by_month,
        "channels": channels,
        "warnings": warnings,
        "sim_note": SIM_NOTE,
    }


# ---------------------------------------------------------------- agent analyses

def age_band() -> dict:
    sql = f"""SELECT CASE WHEN husband_age <= 39 AND wife_age <= 36 THEN 'Both in band'
            WHEN husband_age <= 39 THEN 'Only husband in band'
            WHEN wife_age <= 36 THEN 'Only wife in band'
            ELSE 'Neither in band' END AS pairing,
       COUNT(*) AS n, ROUND(AVG(success) * 100, 1) AS success_rate
FROM couples
GROUP BY pairing
ORDER BY success_rate DESC;"""
    rows = query(sql)
    cliff = query("""SELECT husband_age, ROUND(AVG(success) * 100, 0) rate FROM couples
                     WHERE husband_age IN (39, 40) GROUP BY husband_age""")
    cliff_txt = ", ".join(f"husbands aged {r['husband_age']}: {r['rate']:.0f}%" for r in cliff)
    best = rows[0]
    return {
        "intent": "age_band", "topic": "matching", "source": "course",
        "title": "Success rate by age-band pairing (husband ≤ 39, wife ≤ 36)",
        "sql": sql, "rows": rows,
        "chart": {"type": "bar", "labels": [r["pairing"] for r in rows],
                  "values": [r["success_rate"] for r in rows], "unit": "%", "label": "Success rate"},
        "facts": [f"{r['pairing']}: {r['success_rate']}% success (n={r['n']:,})" for r in rows] + [cliff_txt],
        "warnings": [COURSE_NOTE, SELECTION_NOTE,
                     f"The jump ({cliff_txt}) is too sharp to be natural. Age may stand in for things "
                     "not recorded, such as prior marriage or readiness. " + CORRELATION_NOTE]
                    + _small_groups(rows, "pairing"),
        "template": (f"Couples where both partners are in the age band succeed {best['success_rate']}% of the "
                     f"time (n={best['n']:,}); every other pairing is far lower. Recommendation: introduce "
                     "in-band members to each other first, and use income and religion only as tie-breakers."),
    }


def dating_by_month(religion: str = "All") -> list[dict]:
    """Success by whole month of dating (under 25 months), split by the age band."""
    where, params = _where(religion, "All")
    where = (where + " AND " if where else "WHERE ") + "months_dating < 25"
    return query(f"""
        SELECT CAST(months_dating AS INT) AS month, COUNT(*) AS n,
               ROUND(AVG(success) * 100, 1) AS all_rate,
               SUM({IN_BAND}) AS in_n,
               ROUND(AVG(CASE WHEN {IN_BAND} THEN success END) * 100, 1) AS in_rate,
               SUM(NOT ({IN_BAND})) AS out_n,
               ROUND(AVG(CASE WHEN NOT ({IN_BAND}) THEN success END) * 100, 1) AS out_rate
        FROM couples {where}
        GROUP BY month ORDER BY month""", params)


def dating_length() -> dict:
    sql = f"""SELECT CASE WHEN months_dating <= 6 THEN '0-6 months'
            WHEN months_dating <= 12 THEN '6-12 months'
            WHEN months_dating <= 24 THEN '12-24 months'
            ELSE 'Over 24 months' END AS dating_length,
       SUM({IN_BAND}) AS in_band_n,
       ROUND(AVG(CASE WHEN {IN_BAND} THEN success END) * 100, 1) AS in_band_rate,
       SUM(NOT ({IN_BAND})) AS outside_n,
       ROUND(AVG(CASE WHEN NOT ({IN_BAND}) THEN success END) * 100, 1) AS outside_rate
FROM couples
GROUP BY dating_length
ORDER BY MIN(months_dating);"""
    rows = query(sql)
    months = dating_by_month()
    fmt = lambda v: "no couples" if v is None else f"{v}%"
    return {
        "intent": "dating", "topic": "matching", "source": "course",
        "title": "Success rate by months of dating, inside vs outside the age band",
        "sql": sql, "rows": rows,
        "chart": {"type": "line", "labels": [str(m["month"]) for m in months], "unit": "%",
                  "x_label": "Months of dating before marriage",
                  "series": [
                      {"label": "Both in age band", "values": [m["in_rate"] for m in months], "n": [m["in_n"] for m in months], "main": True},
                      {"label": "Outside the band", "values": [m["out_rate"] for m in months], "n": [m["out_n"] for m in months]},
                  ]},
        "facts": [f"{r['dating_length']}: in band {fmt(r['in_band_rate'])} (n={r['in_band_n']:,}), "
                  f"outside band {fmt(r['outside_rate'])} (n={r['outside_n']:,})" for r in rows],
        "warnings": [COURSE_NOTE,
                     "Outside the age band success is 0% at every dating length, so the overall 'date longer' "
                     "trend mostly reflects which couples are in the band. " + CORRELATION_NOTE,
                     "Inside the band, success is 0% under 7 months and about 80% from 7 months on, another "
                     "suspiciously sharp cutoff based on few couples (3 to 15 per month under 7 months)."],
        "template": ("Dating length matters only inside the age band: in-band couples succeed about 80% of the time "
                     "after 7 months and almost always after a year, while out-of-band couples stay at 0% however "
                     "long they date. Recommendation: encourage in-band couples to date for about a year, and do not "
                     "expect a longer courtship to rescue an out-of-band match."),
    }


def religion() -> dict:
    sql = """SELECT religion, COUNT(*) AS n, ROUND(AVG(success) * 100, 1) AS success_rate
FROM couples
GROUP BY religion
ORDER BY success_rate DESC;"""
    rows = query(sql)
    return {
        "intent": "religion", "topic": "matching", "source": "course",
        "title": "Success rate by religion match",
        "sql": sql, "rows": rows,
        "chart": {"type": "bar", "labels": [r["religion"] for r in rows],
                  "values": [r["success_rate"] for r in rows], "unit": "%", "label": "Success rate"},
        "facts": [f"Religion {r['religion']}: {r['success_rate']}% (n={r['n']:,})" for r in rows],
        "warnings": [COURSE_NOTE, "The gap is much smaller than the age-band gap, and part of it may "
                     "come from age differences between the groups. " + CORRELATION_NOTE]
                    + _small_groups(rows, "religion"),
        "template": ("Couples of the same religion do somewhat better, but the gap is small next to the "
                     "age band. Recommendation: use a religion match as a tie-breaker, not a main rule."),
    }


def income() -> dict:
    sql = """WITH q AS (
    SELECT success, husband_income_m,
           NTILE(4) OVER (ORDER BY husband_income_m) AS quartile
    FROM couples)
SELECT 'Q' || quartile AS income_quartile,
       ROUND(MIN(husband_income_m)) || '-' || ROUND(MAX(husband_income_m)) || 'm won' AS income_range,
       COUNT(*) AS n, ROUND(AVG(success) * 100, 1) AS success_rate
FROM q
GROUP BY quartile
ORDER BY quartile;"""
    rows = query(sql)
    return {
        "intent": "income", "topic": "matching", "source": "course",
        "title": "Success rate by husband's income quartile",
        "sql": sql, "rows": rows,
        "chart": {"type": "bar", "labels": [f"{r['income_quartile']} ({r['income_range']})" for r in rows],
                  "values": [r["success_rate"] for r in rows], "unit": "%", "label": "Success rate"},
        "facts": [f"{r['income_quartile']} {r['income_range']}: {r['success_rate']}% (n={r['n']:,})" for r in rows],
        "warnings": [COURSE_NOTE, "Income in this dataset was generated from job, education and age, "
                     "so the income effect is mixed up with the age effect. " + CORRELATION_NOTE],
        "template": ("Higher-income husbands have higher success rates, but income is tied to age here. "
                     "Recommendation: treat income as a tie-breaker after the age band."),
    }


def target_segment() -> dict:
    sql = """SELECT 'Women aged 36 or under' AS segment, SUM(wife_age <= 36) AS members_in_band,
       ROUND(AVG(CASE WHEN wife_age <= 36 THEN success END) * 100, 1) AS success_rate
FROM couples
UNION ALL
SELECT 'Men aged 39 or under', SUM(husband_age <= 39),
       ROUND(AVG(CASE WHEN husband_age <= 39 THEN success END) * 100, 1)
FROM couples;"""
    rows = query(sql)
    women, men = rows[0]["members_in_band"], rows[1]["members_in_band"]
    return {
        "intent": "segment", "topic": "acquisition", "source": "course",
        "title": "Which side of the market is short? In-band women vs in-band men",
        "sql": sql, "rows": rows,
        "chart": {"type": "bar", "labels": [r["segment"] for r in rows],
                  "values": [r["members_in_band"] for r in rows], "unit": "", "label": "In-band members"},
        "facts": [f"{r['segment']}: {r['members_in_band']:,} members, {r['success_rate']}% success" for r in rows]
                 + [f"Shortfall: {men - women} fewer in-band women than in-band men"],
        "warnings": [COURSE_NOTE, "These counts come from married couples, not from the firm's real "
                     "applicant pool, so the true shortage is unknown.", SELECTION_NOTE],
        "template": (f"There are {women:,} in-band women but {men:,} in-band men, so women aged 36 or under "
                     "are the short side of the market. Recommendation: put the next recruiting push into "
                     "women aged 36 and under."),
    }


def channel_costs() -> dict:
    sql = """SELECT c.channel_name,
       COUNT(*) AS signups,
       SUM(m.gender = 'F' AND m.age <= 36) AS women_in_band,
       c.cost_per_signup_k * COUNT(*) AS spend_k,
       ROUND(c.cost_per_signup_k * COUNT(*) * 1.0
             / NULLIF(SUM(m.gender = 'F' AND m.age <= 36), 0)) AS cost_per_in_band_woman_k
FROM sim_members m
JOIN sim_channels c ON m.channel_id = c.channel_id
GROUP BY c.channel_id
ORDER BY cost_per_in_band_woman_k;"""
    rows = query(sql)
    best = rows[0]
    return {
        "intent": "channel", "topic": "acquisition", "source": "simulated",
        "title": "SIMULATED · Cost per in-band woman by acquisition channel",
        "sql": sql, "rows": rows,
        "chart": {"type": "bar", "labels": [r["channel_name"] for r in rows],
                  "values": [r["cost_per_in_band_woman_k"] for r in rows], "unit": "thousand won",
                  "label": "Cost per in-band woman (k won)"},
        "facts": [f"{r['channel_name']}: {r['women_in_band']} in-band women from {r['signups']} sign-ups, "
                  f"{r['cost_per_in_band_woman_k']:.0f}k won each" for r in rows],
        "warnings": [SIM_NOTE] + _small_groups(rows, "channel_name", "women_in_band", "in-band women"),
        "template": (f"In the simulated data, {best['channel_name']} is the cheapest way to sign up an in-band "
                     f"woman ({best['cost_per_in_band_woman_k']:.0f}k won each). This is a demonstration only: the "
                     "firm must start recording each member's channel before it can make this decision."),
    }


ANALYSES = {
    "age_band": age_band,
    "dating": dating_length,
    "religion": religion,
    "income": income,
    "segment": target_segment,
    "channel": channel_costs,
}
