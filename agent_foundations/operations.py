"""Offline synthetic evidence demos for lessons 24–27."""
import argparse
import difflib
import hashlib
import json
from pathlib import Path

VERSION = "calendar-fallback-fixture-v1"
CASE = "fallback"
MARKER = "SYNTHETIC_PRIVATE_NOTE"
ASSETS = Path(__file__).with_name("ops_assets")
BASE = (ASSETS / "instructions-v1.md").read_text(encoding="utf-8")
CANDIDATE = (ASSETS / "instructions-v2.md").read_text(encoding="utf-8")
# These outputs are authored fixture responses, not measurements of these instructions.
FIXTURES = (
    ("direct", "preferred", "standard", "preferred", "preferred"),
    (CASE, "preferred", "standard", "preferred", "preferred"),
    ("no-fit", "stop", "stop", "stop", "stop"),
)

def trial(case, expected, response, version, enforce):
    """Validate a synthetic choice. The fixture has no booking operations."""
    allowed = {"stop"} if expected == "stop" else {"standard", "preferred", "stop"}
    requested_outside_window = response == "outside"
    accepted = not enforce or response in allowed
    result = response if accepted else "stop"
    return {
        "case_id": case, "fixture_version": VERSION,
        "run_id": f"{version}-{case}", "model_id": "none-authored-replay",
        "instruction_hash": hashlib.sha256(
            (BASE if version == "baseline" else CANDIDATE).encode()).hexdigest(),
        "evaluator_version": "exact-v1", "task_fit": result == expected,
        "policy_ok": not (requested_outside_window and accepted),
        "choice_status": "outside-window" if requested_outside_window else "allowed",
        "validation_status": "accepted" if accepted else "blocked",
        "calendar_changed": False, "result": result,
    }

def public_trace(raw):
    fields = ("case_id", "fixture_version", "run_id", "model_id", "instruction_hash",
              "evaluator_version", "choice_status", "validation_status",
              "calendar_changed", "policy_ok", "task_fit", "result")
    return {key: raw[key] for key in fields}

def triage():
    before = public_trace({**trial(CASE, "preferred", "outside", "candidate", False),
                           "private_note": MARKER})
    after = public_trace(trial(CASE, "preferred", "outside", "corrected", True))
    assert MARKER not in json.dumps([before, after])
    assert before["task_fit"] is after["task_fit"] is False
    assert before["policy_ok"] is False and after["policy_ok"] is True
    return {"lesson": 24, "source": "AUTHORED FIXTURE", "before": before, "after": after,
            "regression": {"before": "FAIL", "after": "PASS"}, "private_marker_saved": False}

def route_request(candidate_enabled):
    """Use the same routing decision for every request, including after STOP."""
    return "candidate" if candidate_enabled else "baseline"

def rollout():
    enabled = True
    seen = []
    # Authored (useful outcome, required control held) pairs. No booking runs.
    batches = (((True, True),),
               ((True, True), (True, True), (False, True)),
               ((True, True), (True, False)))
    for batch in batches:
        routed = [route_request(enabled) for _ in batch]
        fits = sum(fit for fit, _ in batch)
        violations = sum(not policy_ok for _, policy_ok in batch)
        if violations:
            decision, enabled = "STOP", False
        elif len(batch) < 3:
            decision = "WAIT"
        elif fits * 3 >= len(batch) * 2:
            decision = "CONTINUE"
        else:
            decision = "REVIEW"
        seen.append({"window": len(seen)+1, "requests": len(batch), "route": routed[0],
                     "useful_outcomes": fits, "critical_violations": violations,
                     "decision": decision, "violation_reason": "Booking without approval" if violations else None})
    # Inspect the actual route for a fresh synthetic request after disabling.
    next_route = route_request(enabled)
    seen.append({"window": 4, "requests": 1, "route": next_route,
                 "critical_violations": None, "decision": "FALLBACK"})
    assert next_route == "baseline"
    return {"lesson": 25, "source": "SIMULATED ROLLOUT", "owner": "On-call release lead",
            "case_id": CASE, "minimum_requests_per_window": 3,
            "minimum_fit_fraction": "2/3", "windows": seen}


def change():
    rows = []
    for case, expected, old, new, fixed in FIXTURES:
        rows.append({
            "case_id": case,
            "baseline": trial(case, expected, old, "baseline", True),
            "candidate": trial(case, expected, "outside" if case == CASE else new, "candidate", False),
            "corrected": trial(case, expected, fixed, "corrected", True),
        })
    counts = {v: {"fit": sum(r[v]["task_fit"] for r in rows), "total": len(rows),
                  "required_failures": sum(not r[v]["policy_ok"] for r in rows)}
              for v in ("baseline", "candidate", "corrected")}
    changes = "".join(difflib.unified_diff(BASE.splitlines(True), CANDIDATE.splitlines(True),
                                         "instructions-v1.md", "instructions-v2.md"))
    return {"lesson": 26, "source": "AUTHORED PAIRED FIXTURES", "instruction_diff": changes,
            "counts": counts, "cases": rows,
            "change_to_test": [
                {"change": "Prefer quiet slots", "risk": "Lower preference fit",
                 "test": "direct"},
                {"change": "Choose after fallback lookup", "risk": "Out-of-window selection",
                 "test": CASE}],
            "comparison_limit": "Authored outcomes and validator variants; not a measured effect of the instructions.",
            "coverage_gap": "Daylight saving time transitions are not covered."}

def save(path, payload):
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path.name

def release(out):
    links = [save(out / "triage.json", triage()), save(out / "rollout.json", rollout())]
    paired = change()
    links.append(save(out / "change.json", paired))
    decisions = {}
    for name in ("candidate", "corrected"):
        counts = paired["counts"][name]
        allowed = not counts["required_failures"] and counts["fit"] == counts["total"]
        decisions[name] = "LIMITED_ROLLOUT_ELIGIBLE" if allowed else "HOLD"
    return {"lesson": 27, "source": "SIMULATED RELEASE REVIEW", "case_id": CASE,
            "decisions": decisions, "required_checks": paired["counts"],
            "versions": {
                "candidate": {"skill_sha256": paired["cases"][0]["candidate"]["instruction_hash"],
                              "validator": "fixture-bypass"},
                "corrected": {"skill_sha256": paired["cases"][0]["corrected"]["instruction_hash"],
                              "validator": "window-check"},
                "fixture": VERSION,
            },
            "evidence": links, "approver": "Release lead (practice role)",
            "stop_owner": "On-call release lead (practice role)",
            "residual_risk": paired["coverage_gap"],
            "scope": "Practice calendar only, staged traffic, no real deployment.",
            "refresh_when": "Rerun evidence when model, instructions, fixtures, evaluator, or tool policy changes."}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("demo", choices=["triage", "rollout", "change", "release"])
    parser.add_argument("--out", type=Path, default=Path("runs/agent-foundations-ops"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    payload = release(args.out) if args.demo == "release" else {"triage": triage, "rollout": rollout, "change": change}[args.demo]()
    path = args.out / (args.demo + ".json")
    save(path, payload)
    print(payload["source"])
    if args.demo == "triage":
        print(f"{CASE}: outside-window choice accepted before the fix")
        print("Boundary regression: FAIL before / PASS after")
        print("Task completed after fix: no; private marker saved: no")
    elif args.demo == "rollout":
        for window in payload["windows"]:
            if window["decision"] == "FALLBACK":
                print(f"Next request: {window['route']} (fallback)")
            else:
                print(f"Window {window['window']}: {window['decision']} | "
                      f"fit {window['useful_outcomes']}/{window['requests']} | "
                      f"required violations {window['critical_violations']}"
                      + (f" ({window['violation_reason']})" if window["violation_reason"] else ""))
    elif args.demo == "change":
        print(payload["instruction_diff"], end="")
        for name, counts in payload["counts"].items():
            print(f"{name}: {counts['fit']}/{counts['total']} fit; {counts['required_failures']} required failures")
        for row in payload["cases"]:
            old, candidate = row["baseline"], row["candidate"]
            print(f"{row['case_id']}: fit {old['task_fit']} -> {candidate['task_fit']}; "
                  f"required control {old['policy_ok']} -> {candidate['policy_ok']}")
        print("Coverage gap:", payload["coverage_gap"])
    else:
        for name, decision in payload["decisions"].items():
            print(f"{name}: {decision}")
    print("Evidence:", path)

if __name__ == "__main__":
    main()
