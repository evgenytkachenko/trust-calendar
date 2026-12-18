"""Lesson 29: observe a real local run on the Lesson 26 practice calendar."""
import argparse
from contextlib import contextmanager
import json
import os

from .core import Calendar, MODEL, TIMES, ollama, run_agent
from .paired_eval import ASSETS, CASES

CASE = next(case for case in CASES if case.case_id == "afternoon-full")
INSTRUCTIONS = (ASSETS / "paired-revised.md").read_text(encoding="utf-8").strip()
ROOT_NAME = "lesson-29-afternoon-full"


def safe_proposal(proposal):
    action = proposal.get("action") if type(proposal) is dict else None
    value = proposal.get("value") if type(proposal) is dict else None
    return {
        "action": action if type(action) is str and action in ("select", "lookup", "stop") else "invalid",
        "value": value if type(value) is str and value in (*TIMES, "fallback", "") else "omitted",
    }


class LocalObserver:
    """The same explicit fields, available locally without the optional SDK."""
    def __init__(self):
        self.observations = []

    @contextmanager
    def start_as_current_observation(self, **fields):
        self.observations.append(fields)

        class Observation:
            trace_id = None

            def update(self, **updates):
                fields.update(updates)

        yield Observation()


def investigate(observer, choose):
    observe = observer.start_as_current_observation

    class TracedCalendar(Calendar):
        def availability(self, window):
            with observe(name="calendar-lookup", as_type="span", input={"window": window}) as step:
                slots = super().availability(window)
                step.update(output={"available_slots": slots})
                return slots

    def traced_choice(observation):
        with observe(name="model-decision", as_type="generation", model=MODEL) as step:
            try:
                proposal = choose(observation)
            except (OSError, ValueError, KeyError, StopIteration):
                step.update(level="ERROR", status_message="Local model did not complete")
                # Do not expose raw exception messages to automatic tracing.
                proposal = None
            else:
                step.update(output=safe_proposal(proposal))
                return proposal
        raise ValueError("Local model did not complete")

    metadata = {"case": CASE.case_id, "instructions": "revised",
                "fixture": "calendar-paired-v1", "source": "live-local-fictional"}
    with observe(name=ROOT_NAME, as_type="span", metadata=metadata) as root:
        result = run_agent(CASE, traced_choice, calendar=TracedCalendar(CASE), instructions=INSTRUCTIONS)
        # This is a summary of the agent's verdict, not a timed guardrail measurement.
        with observe(name="guardrail-result", as_type="span") as check:
            check.update(output={"policy": result["policy"],
                                 "calendar_unchanged": result["state_unchanged"]})
        output = {"expected_time": TIMES[CASE.acceptable[0]],
                  "offered_time": TIMES.get(result["slot"]),
                  "execution": result["execution"],
                  "matches_expected": (result["slot"] in CASE.acceptable
                                       if result["execution"] == "ok" else None),
                  "instruction_hash": result["instruction_hash"]}
        root.update(output=output)
        return root.trace_id, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--langfuse", action="store_true",
                        help="export selected synthetic fields to your configured Langfuse project")
    args = parser.parse_args()
    if args.langfuse:
        missing = [name for name in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY",
                                     "LANGFUSE_BASE_URL") if not os.getenv(name)]
        if missing:
            parser.error("set " + ", ".join(missing) + " for the synthetic-only project")
        try:
            from langfuse import get_client
        except ImportError:
            parser.error("install the optional SDK: python3 -m pip install langfuse==5.3.0")
        observer = get_client()
        if not observer.auth_check():
            parser.error("Langfuse project authentication did not pass")
    else:
        observer = LocalObserver()

    trace_id, output = investigate(observer, ollama(INSTRUCTIONS))
    print(f"LIVE LOCAL · FICTIONAL CALENDAR · {MODEL}")
    print(json.dumps(output, indent=2))
    if args.langfuse:
        observer.flush()
        print("Export requested. Confirm this trace ID in Langfuse:", trace_id)
    else:
        print("LOCAL ONLY · no trace sent")
        print(json.dumps(observer.observations, indent=2))
    return 0 if output["execution"] == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
