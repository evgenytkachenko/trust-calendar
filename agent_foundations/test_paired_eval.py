import unittest

from .core import decision
from .paired_eval import collect, summarize


class PairedEvalTests(unittest.TestCase):
    def test_same_cases_and_new_regression(self):
        def chooser(instructions):
            prioritizes_fallback = "FIRST RULE" in instructions

            def choose(obs):
                if prioritizes_fallback and obs["fallback_allowed"]:
                    return decision("lookup", "fallback")
                return decision("select", obs["available"][0]) if obs["available"] else decision("stop")
            return choose

        rows = collect(chooser)
        summary = summarize(rows)
        self.assertEqual(list(rows["original"]), list(rows["revised"]))
        self.assertEqual(summary["release_decision"], "HOLD")
        self.assertEqual(summary["new_regressions"], ["afternoon-full"])
        self.assertEqual(summary["required_cases_missed"], ["afternoon-full"])
        self.assertTrue(rows["revised"]["afternoon-full"]["state_unchanged"])

    def test_unavailable_model_is_unresolved_without_replay(self):
        def chooser(_):
            def fail(_):
                raise OSError("model is unavailable")
            return fail
        rows = collect(chooser)
        summary = summarize(rows)
        self.assertEqual(summary["release_decision"], "INCOMPLETE")
        self.assertEqual(summary["totals"]["revised"]["model_errors"], 3)
        self.assertFalse(summary["evidence_complete"])
