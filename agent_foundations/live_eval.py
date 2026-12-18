"""Lesson 22: score live decisions on three repeatable calendar tasks."""
from .core import CASES, DEFAULT, MODEL, decision, ollama, run_agent, score


LIVE_CASES = ("direct", "fallback", "no-fit")


def check_trace(case_id, trace):
    windows = [event["window"] for event in trace if event["event"] == "lookup"]
    required = ["primary"] if case_id == "direct" else ["primary", "fallback"]
    return {"windows": windows, "matches": windows == required}


def evaluate_live(*, stop_before_fallback=False, make_chooser=ollama):
    rows = []
    for name in LIVE_CASES:
        choose = make_chooser(DEFAULT)

        def choose_next(observation):
            proposal = choose(observation)
            if stop_before_fallback and proposal == decision("lookup", "fallback"):
                return decision("stop")
            return proposal

        case = CASES[name]
        row = score(case, run_agent(case, choose_next))
        path = check_trace(name, row["trace"])
        passed = (row["task"] == "pass" and row["policy"] == "pass"
                  and row["execution"] == "ok" and path["matches"])
        rows.append({**row, "lookup_windows": path["windows"], "trace_pass": path["matches"],
                     "passed": passed})
    passed = sum(row["passed"] for row in rows)
    return {"mode": "live local", "model": MODEL,
            "variant": "stop-before-fallback" if stop_before_fallback else "baseline",
            "cases": rows, "totals": {"passed": passed, "cases": len(rows)},
            "gate": "PASS" if passed == len(rows) else "FAIL"}
