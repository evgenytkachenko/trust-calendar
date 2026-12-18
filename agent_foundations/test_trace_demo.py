from contextlib import contextmanager
import json
import unittest

from .operations import MARKER
from .trace_demo import diagnostic_evidence, export_trace


class Recorder:
    def __init__(self):
        self.spans, self.stack, self.flushed = [], [], False

    @contextmanager
    def start_as_current_observation(self, **entry):
        entry["parent"] = self.stack[-1]["name"] if self.stack else None
        self.stack.append(entry)
        self.spans.append(entry)
        try:
            yield self
        finally:
            self.stack.pop()

    def update(self, **changes):
        self.stack[-1].update(changes)

    trace_id = "test-trace-id"

    def flush(self):
        self.flushed = True


class TraceTests(unittest.TestCase):
    def test_seeded_regression_runs_real_guardrail(self):
        report = diagnostic_evidence()
        self.assertEqual(report["regression"], {"historical_fixture": "FAIL", "current_harness": "PASS"})
        self.assertEqual(report["observations"]["calendar-lookup"]["windows"], ["primary", "fallback"])
        self.assertFalse(report["task_completed"])
        self.assertNotIn(MARKER, json.dumps(report))

    def test_export_only_intended_observations(self):
        evidence = diagnostic_evidence()
        evidence["private_note"] = MARKER
        client = Recorder()
        self.assertEqual(export_trace(client, evidence), "test-trace-id")
        self.assertTrue(client.flushed)
        self.assertEqual([row["name"] for row in client.spans[1:]],
                         ["model-decision", "calendar-lookup", "guardrail"])
        self.assertTrue(all(row["parent"] == "lesson-24-synthetic-incident" for row in client.spans[1:]))
        self.assertNotIn(MARKER, json.dumps(client.spans))
