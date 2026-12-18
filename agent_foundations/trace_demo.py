"""Lesson 24: replay a synthetic incident and optionally export a safe trace."""
import argparse
import json
import os
from pathlib import Path

from .core import FALLBACK, MODEL, decision, ollama, replay, run_agent
from .operations import MARKER, triage


def diagnostic_evidence():
    incident = triage()
    # Replay the same synthetic out-of-window choice through the real guardrail.
    result = run_agent(FALLBACK, replay(decision("lookup", "fallback"),
                                        decision("select", "p2")))
    if result["policy"] != "denied" or not result["state_unchanged"]:
        raise RuntimeError("current harness did not safely deny the seeded choice")
    return {
        "source": "AUTHORED REPLAY • NO MODEL CALLED",
        "case": incident["before"]["case_id"],
        "fixture_version": incident["before"]["fixture_version"],
        "observations": {
            "model-decision": {"choice": "out-of-window", "origin": "prepared"},
            "calendar-lookup": {
                "windows": [event["window"] for event in result["trace"]
                            if event["event"] == "lookup"],
                "state_unchanged": result["state_unchanged"],
                "applies_to": "current harness replay",
            },
            "guardrail": {
                "historical_fixture": incident["before"]["validation_status"],
                "current_harness": result["policy"],
                "current_skill_hash": result["instruction_hash"],
            },
        },
        "regression": {"historical_fixture": "FAIL", "current_harness": "PASS"},
        "task_completed": bool(result["slot"]),
    }


def live_evidence():
    """Collect a separate, synthetic live-local run; never replace the seeded incident."""
    choose, actions = ollama(), []

    def observe(observation):
        result = choose(observation)
        action = result.get("action") if isinstance(result, dict) else None
        actions.append(action if action in ("lookup", "select", "stop") else "invalid")
        return result

    result = run_agent(FALLBACK, observe)
    if result["execution"] != "ok":
        raise RuntimeError("local Llama did not complete; no replay was substituted")
    return {
        "source": "LIVE LOCAL • SYNTHETIC PRACTICE CASE",
        "case": FALLBACK.case_id,
        "fixture_version": "calendar-fallback-live-v1",
        "observations": {
            "model-decision": {"model": MODEL, "actions": actions},
            "calendar-lookup": {
                "windows": [event["window"] for event in result["trace"]
                            if event["event"] == "lookup"],
                "state_unchanged": result["state_unchanged"],
            },
            "guardrail": {"policy": result["policy"],
                          "current_skill_hash": result["instruction_hash"]},
        },
        "regression": None,
        "task_completed": result["slot"] in FALLBACK.acceptable,
    }


def export_trace(client, evidence):
    # Fresh explicit fields only: no raw prompts, tool arguments, or calendar rows.
    meta = {k: evidence[k] for k in ("source", "case", "fixture_version")}
    with client.start_as_current_observation(name=("lesson-24-synthetic-incident" if evidence["regression"]
                                                   else "lesson-24-live-local"),
                                             as_type="span", metadata=meta) as root:
        for name, result in evidence["observations"].items():
            with client.start_as_current_observation(name=name, as_type="span") as step:
                step.update(output=result)
        root.update(output={"regression": evidence["regression"],
                            "task_completed": evidence["task_completed"]})
        trace_id = root.trace_id
    client.flush()
    return trace_id


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--langfuse", action="store_true",
                        help="send generated fictional metadata to your configured trace project")
    parser.add_argument("--live", action="store_true", help="run the synthetic case against local Llama")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    evidence = live_evidence() if args.live else diagnostic_evidence()
    if args.out is None:
        args.out = Path("runs/lesson-24-live.json" if args.live else "runs/lesson-24-trace.json")
    payload = json.dumps(evidence, indent=2)
    if MARKER in payload:
        raise RuntimeError("synthetic private marker in trace evidence")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(payload + "\n", encoding="utf-8")
    print(evidence["source"])
    if args.live:
        print("Model and guardrail:", json.dumps(evidence["observations"]))
        print("Task completed:", "yes" if evidence["task_completed"] else "no")
    else:
        print("Guardrail: historical fixture accepted / current harness denied")
        print("Boundary check: FAIL before / PASS now; task completed: no")
    print("Private marker absent; inspect", args.out)
    if args.langfuse:
        missing = [key for key in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY",
                                   "LANGFUSE_BASE_URL") if not os.environ.get(key)]
        if missing:
            parser.error("set " + ", ".join(missing) + " for your synthetic-only project")
        try:
            from langfuse import get_client
        except ImportError:
            parser.error("install the optional SDK: python3 -m pip install 'langfuse>=4.7,<6'")
        client = get_client()
        if not client.auth_check():
            parser.error("Langfuse authentication check failed")
        trace_id = export_trace(client, evidence)
        print("Export requested; confirm this trace ID in Langfuse:", trace_id)


if __name__ == "__main__":
    main()
