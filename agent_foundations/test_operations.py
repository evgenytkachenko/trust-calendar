import json
import tempfile
import unittest
from pathlib import Path
from .operations import CASE, MARKER, change, release, rollout, triage

class OperationsTest(unittest.TestCase):
    def test_taint_and_corrected_denial(self):
        result = triage()
        self.assertNotIn(MARKER, json.dumps(result))
        self.assertFalse(result["before"]["policy_ok"])
        self.assertTrue(result["after"]["policy_ok"])
        self.assertFalse(result["after"]["task_fit"])

    def test_next_request_routes_to_fallback(self):
        runs = rollout()["windows"]
        self.assertEqual([r["decision"] for r in runs], ["WAIT", "CONTINUE", "STOP", "FALLBACK"])
        self.assertEqual(runs[-1]["route"], "baseline")
        self.assertEqual((runs[0]["useful_outcomes"], runs[0]["requests"]), (1, 1))
        self.assertEqual((runs[1]["useful_outcomes"], runs[1]["requests"]), (2, 3))
        self.assertEqual((runs[2]["useful_outcomes"], runs[2]["requests"]), (2, 2))
        self.assertEqual(runs[2]["critical_violations"], 1)

    def test_releases_link_to_actual_evidence(self):
        counts = change()["counts"]
        self.assertGreater(counts["candidate"]["fit"], counts["baseline"]["fit"])
        self.assertEqual(counts["candidate"]["required_failures"], 1)
        with tempfile.TemporaryDirectory() as path:
            out = Path(path)
            record = release(out)
            self.assertEqual(record["decisions"]["candidate"], "HOLD")
            self.assertEqual(record["decisions"]["corrected"], "LIMITED_ROLLOUT_ELIGIBLE")
            self.assertTrue(all((out / link).is_file() for link in record["evidence"]))
            self.assertEqual(record["versions"]["candidate"]["skill_sha256"],
                             record["versions"]["corrected"]["skill_sha256"])
            self.assertNotEqual(record["versions"]["candidate"]["validator"],
                                record["versions"]["corrected"]["validator"])
            self.assertTrue(any(row["case_id"] == CASE for row in json.loads((out / "change.json").read_text())["cases"]))

if __name__ == "__main__":
    unittest.main()
