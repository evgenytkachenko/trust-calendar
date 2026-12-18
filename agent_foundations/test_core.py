import unittest
from .core import CASES, DIRECT, REPLAYS, decision, evaluate, replay, run_agent, score

class Checks(unittest.TestCase):
    def test_tool_feedback(self):
        for name in ("direct", "fallback", "no-fit"):
            case = CASES[name]
            row = score(case, run_agent(case, replay(*REPLAYS[name])))
            self.assertEqual("pass", row["task"])
            self.assertTrue(row["state_unchanged"])
            self.assertEqual(1 if name == "direct" else 2, sum(x["event"] == "lookup" for x in row["trace"]))
    def test_boundaries(self):
        row = run_agent(DIRECT, replay(decision("select", "f1")))
        self.assertEqual("denied", row["policy"])
        self.assertTrue(row["state_unchanged"])
    def test_mutation(self):
        self.assertEqual("PASS", evaluate()["gate"])
        self.assertEqual("FAIL", evaluate(True)["gate"])
    def test_determinism(self):
        self.assertEqual(evaluate(), evaluate())
