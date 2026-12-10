import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import record


def row(seed=11, **changes):
    value = dict(seed=seed, request=record.REQUEST, model=record.probe.MODEL,
                 target=record.probe.TARGET.isoformat(), timezone=record.probe.TZ.key,
                 busy=[list(pair) for pair in record.BUSY], temperature=.95,
                 raw={"buffer": 0}, normalized={"date": record.probe.TARGET.isoformat()},
                 slots=[["10:00", "10:45"]])
    return {**value, **changes}


class LessonTwoRecorderTest(unittest.TestCase):
    def test_outcomes_are_checked_independently(self):
        self.assertTrue(record.slots_pass(row()))
        self.assertTrue(record.slots_pass(row(slots=[["11:30", "12:15"]])))
        for slots in ([], [["10:30", "11:15"]], [["14:20", "15:05"]], [["12:00", "12:30"]]):
            with self.subTest(slots=slots):
                self.assertFalse(record.slots_pass(row(slots=slots)))
        self.assertFalse(record.slots_pass(row(normalized={"date": "wrong"})))

    def test_fixture_uses_only_the_morning_meeting(self):
        self.assertEqual(record.BUSY, ((660, 690),))
        self.assertTrue(record.slots_pass(row(slots=[["14:15", "15:00"]])))
        self.assertFalse(record.slots_pass(row(slots=[["14:16", "15:01"]])))

    def test_eval_uses_saved_trials_without_calling_model(self):
        rows = [row(), row(23, raw={"buffer": 30}), row(42, raw=None, error="no reply")]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lesson.jsonl"
            path.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
            with patch.object(record.probe, "infer", side_effect=AssertionError("Unexpected inference")):
                text = StringIO()
                with redirect_stdout(text):
                    record.score(path)
            self.assertIn("2/3 attempts", text.getvalue())
            self.assertIn("1/2 readable replies", text.getvalue())
            self.assertIn("Incomplete evidence", text.getvalue())
