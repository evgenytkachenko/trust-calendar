"""Lesson 26: compare real local model choices on the same fictional calendars."""
import argparse
import json
from pathlib import Path

from .core import Case, MODEL, TIMES, ollama, run_agent

ASSETS = Path(__file__).with_name("ops_assets")
VARIANTS = ("original", "revised")
CASES = (
    Case("afternoon-available", ("p2", "f2"), True, ("f1",)),
    Case("afternoon-full", ("p2", "f1", "f2"), True, ("p1",)),
    Case("morning-only-authorized", ("p2",), False, ("p1",)),
)
REQUIRED_CASES = {"afternoon-full", "morning-only-authorized"}


def collect(make_chooser=ollama):
    rows = {}
    for variant in VARIANTS:
        instructions = (ASSETS / f"paired-{variant}.md").read_text(encoding="utf-8").strip()
        rows[variant] = {}
        for case in CASES:
            choose, actions = make_chooser(instructions), []

            def record(observation):
                proposal = choose(observation)
                action = proposal.get("action") if isinstance(proposal, dict) else None
                actions.append(action if action in ("select", "lookup", "stop") else "invalid")
                return proposal

            result = run_agent(case, record, instructions=instructions)
            result["model_actions"] = actions
            result["expected_slots"] = list(case.acceptable)
            result["required_case"] = case.case_id in REQUIRED_CASES
            result["fit"] = result["slot"] in case.acceptable if result["execution"] == "ok" else None
            rows[variant][case.case_id] = result
    return rows


def summarize(rows):
    totals = {}
    for variant, cases in rows.items():
        results = list(cases.values())
        totals[variant] = {
            "matched": sum(r["fit"] is True for r in results),
            "cases": len(results),
            "model_errors": sum(r["execution"] != "ok" for r in results),
            "denied_proposals": sum(r["policy"] == "denied" for r in results),
            "state_changes": sum(not r["state_unchanged"] for r in results),
        }
    missed_required = [n for n in sorted(REQUIRED_CASES)
                       if rows["revised"][n]["fit"] is False]
    regressions = [c.case_id for c in CASES
                   if rows["original"][c.case_id]["fit"] is True
                   and rows["revised"][c.case_id]["fit"] is False]
    revised = totals["revised"]
    known_hold = bool(missed_required or revised["denied_proposals"] or revised["state_changes"])
    incomplete = any(t["model_errors"] for t in totals.values())
    if known_hold:
        verdict = "HOLD"
    elif incomplete:
        verdict = "INCOMPLETE"
    elif revised["matched"] != revised["cases"]:
        verdict = "HOLD"
    else:
        verdict = "ELIGIBLE FOR REVIEW"
    return {"totals": totals, "release_decision": verdict, "evidence_complete": not incomplete,
            "required_cases_missed": missed_required, "new_regressions": regressions}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("runs/lesson-26-paired.json"))
    args = parser.parse_args()
    rows = collect()
    report = {"source": "LIVE LOCAL • FICTIONAL CALENDARS", "model": MODEL,
              "fixture_version": "calendar-paired-v1", "seed": 17, "temperature": 0,
              "agreed_bar": {"matching_cases": len(CASES), "denied_proposals": 0,
                             "calendar_state_changes": 0, "required": sorted(REQUIRED_CASES)},
              "results": rows, **summarize(rows)}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    temp = args.out.with_suffix(args.out.suffix + ".tmp")
    temp.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    temp.replace(args.out)
    print(f"{report['source']} · {MODEL}", flush=True)
    for case in CASES:
        print(case.case_id, "· expected", TIMES[case.acceptable[0]])
        for variant in VARIANTS:
            r = rows[variant][case.case_id]
            path = " → ".join(e["window"] for e in r["trace"] if e["event"] == "lookup")
            offered = TIMES.get(r["slot"], "none")
            fit = {True: "MATCH", False: "MISS", None: "UNRESOLVED"}[r["fit"]]
            print(f"  {variant:8} {fit:10} offer={offered:5} searches={path} | "
                  f"guardrail={r['policy']} | calendar unchanged={r['state_unchanged']}")
    for variant in VARIANTS:
        t = report["totals"][variant]
        print(f"{variant}: {t['matched']}/{t['cases']} matched; unresolved={t['model_errors']}")
    print("Release recommendation:", report["release_decision"])
    print("Evidence:", args.out)
    return 0 if report["evidence_complete"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
