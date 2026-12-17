"""Checks the SQL agent's safety rules and loop with a scripted stand-in for the model (no API key needed).

Run:  python -m unittest discover tests
"""

import json
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["APP_PASSCODE"] = "test"

from fastapi.testclient import TestClient  # noqa: E402

from app import agent, sql_agent  # noqa: E402
from app.main import app  # noqa: E402

BAND = ("SELECT CASE WHEN husband_age <= 39 AND wife_age <= 36 THEN 'In band' ELSE 'Outside' END AS pairing, "
        "COUNT(*) AS n, ROUND(AVG(success) * 100, 1) AS success_rate FROM couples GROUP BY pairing")
SIM = ("SELECT c.channel_name, COUNT(*) AS n FROM sim_members m JOIN sim_channels c USING (channel_id) "
       "GROUP BY c.channel_name")


class FakeModel:
    """Plays back a list of (tool, arguments) and records what it was sent."""
    def __init__(self, *script):
        self.script, self.seen = list(script), []
        self.chat = NS(completions=NS(create=self.create))

    def create(self, messages, **_):
        self.seen.append([dict(m) for m in messages])
        name, args = self.script.pop(0)
        call = NS(id="c1", function=NS(name=name, arguments=args if isinstance(args, str) else json.dumps(args)))
        return NS(choices=[NS(message=NS(content=None, tool_calls=[call]))])

    def last_tool_reply(self):
        return json.loads(self.seen[-1][-1]["content"])


def final(answer, **kw):
    return ("final_answer", {"title": "T", "answer": answer, "topic": "matching", "chart_type": "bar",
                             "label_column": "pairing", "value_column": "success_rate", "unit": "%", **kw})


class RunSql(unittest.TestCase):
    def refused(self, sql):
        with self.assertRaises(sql_agent.SqlError, msg=sql) as e:
            sql_agent.run_sql(sql)
        return str(e.exception)

    def test_select_cte_window_union(self):
        self.assertEqual(sql_agent.run_sql("SELECT COUNT(*) AS n FROM couples")["rows"], [{"n": 4051}])
        for sql in (f"WITH b AS ({BAND}) SELECT * FROM b",
                    "SELECT q, COUNT(*) n FROM (SELECT NTILE(4) OVER (ORDER BY husband_income_m) q FROM couples) GROUP BY q",
                    "SELECT 'a' k, COUNT(*) n FROM couples UNION ALL SELECT 'b', SUM(success) FROM couples",
                    BAND + ";"):
            res = sql_agent.run_sql(sql)
            self.assertTrue(res["rows"])
            self.assertEqual(res["tables"], {"couples"})

    def test_writes_and_escapes_are_refused(self):
        for sql in ("DELETE FROM couples", "DROP TABLE couples", "UPDATE couples SET success = 1",
                    "INSERT INTO sim_channels VALUES (9, 'x', 1, 1)", "CREATE TABLE t (a)", "PRAGMA table_info(couples)",
                    "ATTACH DATABASE '/tmp/x.db' AS x", "VACUUM INTO '/tmp/x.db'", "SELECT * FROM sqlite_master",
                    "SELECT * FROM pragma_table_info('couples')", "SELECT load_extension('x') FROM couples",
                    "SELECT randomblob(1000000000) FROM couples", "SELECT 1; DROP TABLE couples", "SELECT 1", ""):
            self.refused(sql)
        self.assertEqual(sql_agent.run_sql("SELECT COUNT(*) AS n FROM couples")["rows"][0]["n"], 4051)

    def test_limits(self):
        res = sql_agent.run_sql("SELECT couple_id FROM couples")
        self.assertEqual((len(res["rows"]), res["truncated"]), (sql_agent.MAX_ROWS, True))
        self.assertIn("too long", self.refused("SELECT COUNT(*) FROM couples a, couples b, couples c"))
        self.assertIn("different people", self.refused("SELECT COUNT(*) FROM couples, sim_channels"))
        self.assertIn("same name", self.refused("SELECT success, success FROM couples"))


class Loop(unittest.TestCase):
    def test_fixes_its_own_error_then_answers(self):
        m = FakeModel(("run_sql", {"purpose": "try", "sql": "SELECT age FROM couples"}),
                      ("run_sql", {"purpose": "band", "sql": BAND}),
                      final("In band (39 and 36), 93.3% succeed (n=2,186)."))
        r = sql_agent.run(m, "x", "best ages?")
        self.assertIn("no such column", r["steps"][0]["error"])
        self.assertEqual((r["answered"], r["source"], r["chart"]["values"]), (True, "course", [93.3, 0.0]))
        self.assertTrue(any("synthetic" in w for w in r["warnings"]))

    def test_invented_number_is_sent_back(self):
        m = FakeModel(("run_sql", {"purpose": "band", "sql": BAND}), final("97% succeed."), final("93% succeed."))
        r = sql_agent.run(m, "x", "q")
        self.assertEqual(r["answer"], "93% succeed.")
        self.assertIn("97", m.last_tool_reply()["error"])

    def test_source_comes_from_the_tables_read(self):
        chart = {"label_column": "channel_name", "value_column": "n", "unit": ""}
        m = FakeModel(("run_sql", {"purpose": "ch", "sql": SIM}), final("Instagram leads with 220.", **chart),
                      final("In the simulated data, Instagram leads with 220.", **chart))
        r = sql_agent.run(m, "x", "q")
        self.assertEqual(r["source"], "simulated")
        self.assertIn("SIMULATED", r["warnings"][0])

    def test_no_answer_without_a_query_and_gives_up(self):
        self.assertIsNone(sql_agent.run(FakeModel(*[final("Trust me.")] * sql_agent.MAX_STEPS), "x", "q"))
        self.assertIsNone(sql_agent.run(FakeModel(*[("run_sql", "{bad")] * sql_agent.MAX_STEPS), "x", "q"))

    def test_small_groups_are_flagged(self):
        m = FakeModel(("run_sql", {"purpose": "short", "sql": "SELECT CAST(months_dating AS INT) AS month, COUNT(*) AS n "
                       "FROM couples WHERE months_dating < 7 AND husband_age <= 39 AND wife_age <= 36 GROUP BY month"}),
                      final("Few couples married this fast.", label_column="month", value_column="n", unit=""))
        self.assertTrue(any(w.startswith("Small sample") for w in sql_agent.run(m, "x", "q")["warnings"]))


    def test_misleading_queries_are_sent_back(self):
        c, given = {"couples"}, set()
        self.assertIn("gaps", sql_agent.review("SELECT 1 FROM couples WHERE months_dating BETWEEN 6 AND 12", c, given))
        late = "SELECT AVG(success) FROM couples WHERE husband_age >= 38 AND wife_age >= 35"
        self.assertIn("single year", sql_agent.review(late, c, given))
        self.assertIsNone(sql_agent.review(late, c, given))  # soft rules speak once
        plain = "SELECT religion, AVG(success) FROM couples GROUP BY religion"
        self.assertIn("side by side", sql_agent.review(plain, c, given))
        self.assertIsNone(sql_agent.review(BAND, c, set()))
        self.assertIsNone(sql_agent.review("SELECT wife_age, AVG(success) FROM couples GROUP BY wife_age", c, set()))

    def test_worked_examples_run_and_pass_review(self):
        import re
        found = re.findall(r"(?m)^SELECT.*?(?=\n->|\n\n|\Z)", sql_agent.EXAMPLES, re.S)
        self.assertEqual(len(found), 5)
        for sql in found:
            res = sql_agent.run_sql(sql)
            self.assertGreater(len(res["rows"]), 1)
            self.assertIsNone(sql_agent.review(sql, res["tables"], set()), sql)
            self.assertIsNotNone(sql_agent.build_chart({}, res["rows"]))

    def test_conclusion_must_match_the_table(self):
        res = {"tables": {"couples"}, "rows": [{"k": "a", "in_band_rate": 80.0, "outside_rate": 0.0},
                                                {"k": "b", "in_band_rate": 97.0, "outside_rate": 0.0}]}
        self.assertIn("only when", sql_agent.unsound("Dating longer helps.", res))
        self.assertIn("both limits", sql_agent.unsound("It helps only in the band.", res))
        self.assertIsNone(sql_agent.unsound("It helps only if he is 39 or under and she is 36 or under.", res))

    def test_next_model_when_no_access(self):
        class NoAccess(Exception):
            status_code = 404
        used = []
        def fake_run(_c, model, *_):
            used.append(model)
            if model == "big":
                raise NoAccess
            return {"answered": False}
        agent._cache.clear()
        with patch.object(agent, "MODELS", ["big", "small"]), patch.object(agent, "_client", lambda: 1), \
                patch.object(sql_agent, "run", fake_run):
            self.assertIsNotNone(agent.ask_ai("a"))
            self.assertIsNotNone(agent.ask_ai("b"))
        self.assertEqual(used, ["big", "small", "small"])

    def test_wrong_refusal_is_challenged_once(self):
        no = ("cannot_answer", {"reason": "No."})
        m = FakeModel(no, no)
        self.assertFalse(sql_agent.run(m, "x", "who to recruit?", "segment")["answered"])
        self.assertEqual(len(m.seen), 2)


class Api(unittest.TestCase):
    def setUp(self):
        agent._cache.clear()
        self.http = TestClient(app)

    def ask(self, q, code, model=None):
        with patch.object(agent, "_client", lambda: model):
            return self.http.post("/api/ask", json={"question": q, "passcode": code}).json()

    def test_passcode_gates_the_agent(self):
        m = FakeModel(("run_sql", {"purpose": "band", "sql": BAND}), final("93.3% succeed."))
        self.assertEqual(self.ask("best age?", "", m)["mode"], "template")
        self.assertEqual(m.seen, [])
        self.assertEqual(self.ask("best age?", "test", m)["mode"], "ai")
        self.assertEqual(self.ask("Best  age?", "test", m)["mode"], "ai")  # second time comes from the cache

    def test_refusal_and_fallback(self):
        r = self.ask("What is our profit?", "test", FakeModel(("cannot_answer", {"reason": "No fees in the data."})))
        self.assertEqual((r["answered"], r["mode"], r["answer"]), (False, "ai", "No fees in the data."))
        r = self.ask("Who should we recruit first?", "test", FakeModel())  # model errors out
        self.assertEqual((r["answered"], r["mode"]), (True, "template"))


if __name__ == "__main__":
    unittest.main()
