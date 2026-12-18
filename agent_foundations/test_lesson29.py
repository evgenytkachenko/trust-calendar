import json
import unittest

from .core import replay, decision
from .lesson29 import CASE, LocalObserver, investigate, safe_proposal


class TestLesson29(unittest.TestCase):
    def test_missing_morning_offer_is_distinct_from_guardrail_result(self):
        observer = LocalObserver()
        _, result = investigate(observer, replay(decision("lookup", "fallback"), decision("stop")))
        self.assertIsNone(result["offered_time"])
        self.assertFalse(result["matches_expected"])
        root, first, lookup, second, stop, guardrail = observer.observations
        self.assertEqual(first["output"], {"available_slots": ["p1"]})
        self.assertEqual(lookup["output"]["action"], "lookup")
        self.assertEqual(second["output"], {"available_slots": []})
        self.assertEqual(stop["output"]["action"], "stop")
        self.assertEqual(guardrail["output"], {"policy": "pass", "calendar_unchanged": True})
        self.assertEqual(root["output"]["expected_time"], "10:00")

    def test_match_is_not_forced_to_fail(self):
        _, result = investigate(LocalObserver(), replay(decision("select", "p1")))
        self.assertTrue(result["matches_expected"])

    def test_raw_unrecognized_model_values_do_not_leave_the_process(self):
        observer = LocalObserver()
        investigate(observer, lambda _: decision("fictional-private-title", "fictional-private-title"))
        self.assertNotIn("fictional-private-title", json.dumps(observer.observations))
        self.assertEqual(safe_proposal({"action": "select", "value": []})["value"], "omitted")

    def test_exception_details_are_not_logged(self):
        observer = LocalObserver()

        def fail(_):
            raise OSError("fictional-private-title")

        _, result = investigate(observer, fail)
        self.assertEqual(result["execution"], "model_error")
        self.assertIsNone(result["matches_expected"])
        self.assertNotIn("fictional-private-title", json.dumps(observer.observations))
