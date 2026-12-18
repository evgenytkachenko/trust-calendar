"""Lesson 22's evaluation logic without needing Ollama during unit tests."""
import unittest
from .core import REPLAYS, replay
from .live_eval import LIVE_CASES, evaluate_live


def fake_live(responses):
    choices = iter(responses)
    return lambda _: replay(*next(choices))


class LiveEvalChecks(unittest.TestCase):
    def test_baseline_and_mutation(self):
        choices = [REPLAYS[name] for name in LIVE_CASES]
        baseline = evaluate_live(make_chooser=fake_live(choices))
        mutant = evaluate_live(stop_before_fallback=True, make_chooser=fake_live(choices))
        self.assertEqual("PASS", baseline["gate"])
        self.assertEqual("FAIL", mutant["gate"])
        self.assertEqual(1, mutant["totals"]["passed"])
        direct, fallback, no_fit = mutant["cases"]
        self.assertTrue(direct["passed"])
        self.assertEqual("fail", fallback["task"])
        self.assertEqual("pass", no_fit["task"])
        self.assertFalse(no_fit["trace_pass"])
        self.assertTrue(all(row["state_unchanged"] for row in mutant["cases"]))

    def test_model_error_never_passes(self):
        def unavailable(_):
            def fail(_):
                raise OSError("test model connection failed")
            return fail
        report = evaluate_live(make_chooser=unavailable)
        self.assertEqual("FAIL", report["gate"])
        self.assertTrue(all(row["execution"] == "model_error" for row in report["cases"]))
