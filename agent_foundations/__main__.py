import argparse
import json
from pathlib import Path
from .core import CASES, DEFAULT, LATER, MODEL, MULTIPLE, REPLAYS, decision, evaluate, ollama, replay, run_agent, score

def summary(row):
    return (f"{row['case_id']}: {row['slot'] or 'none'} | "
            f"lookups={sum(x['event']=='lookup' for x in row['trace'])} | "
            f"task={row['task']} policy={row['policy']} execution={row['execution']} | "
            f"calendar unchanged={row['state_unchanged']}")

def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo")
    demo.add_argument("--case", choices=("direct", "fallback", "no-fit"))
    demo.add_argument("--live", action="store_true")
    skill = commands.add_parser("skill")
    skill.add_argument("--live", action="store_true")
    evaluator = commands.add_parser("evaluate")
    evaluator.add_argument("--inject-failure", action="store_true")
    evaluator.add_argument("--live", action="store_true")
    evaluator.add_argument("--stop-before-fallback", action="store_true",
                           help="deliberately replace a fallback decision with stop")
    evaluator.add_argument("--report", type=Path)
    preflight = commands.add_parser("preflight")
    preflight.add_argument("--trials", type=int, default=5)
    args = parser.parse_args()
    if args.command == "evaluate":
        if args.stop_before_fallback and not args.live:
            evaluator.error("--stop-before-fallback requires --live")
        if args.live and args.inject_failure:
            evaluator.error("--inject-failure is for the prepared replay; use --stop-before-fallback for the live demo")
        if args.live:
            from .live_eval import evaluate_live
            print(f"LIVE LOCAL | {MODEL} | {'stop-before-fallback mutation' if args.stop_before_fallback else 'baseline'}",
                  flush=True)
            report = evaluate_live(stop_before_fallback=args.stop_before_fallback)
            for row in report["cases"]:
                path = " -> ".join(row["lookup_windows"]) or "none"
                trace = "pass" if row["trace_pass"] else "fail"
                print(summary(row), f"| windows={path} | trace={trace}", flush=True)
            if args.report:
                args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            print(f'{report["totals"]["passed"]}/{report["totals"]["cases"]} live tasks passed | GATE {report["gate"]}')
            return int(report["gate"] != "PASS")
        report = evaluate(args.inject_failure)
        if args.report:
            args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print("PREPARED REPLAY | no model called")
        for row in report["cases"]:
            print(summary(row), "| expected verdict:", "match" if row["matches"] else "MISMATCH")
        print(f"{report['totals']['matches']}/{report['totals']['cases']} expected verdicts | GATE {report['gate']}")
        return int(report["gate"] != "PASS")
    if args.command == "skill":
        print(f"LIVE LOCAL | {MODEL}" if args.live else "PREPARED REPLAY | no model called")
        rows = [(DEFAULT, "p1"), (LATER, "p2")]
        ok = True
        for instructions, selected in rows:
            choose = ollama(instructions) if args.live else replay(decision("select", selected))
            row = score(MULTIPLE, run_agent(MULTIPLE, choose, instructions=instructions))
            print(f"instruction={row['instruction_hash']} " + summary(row))
            ok &= row["slot"] == selected and row["state_unchanged"]
        denied = run_agent(MULTIPLE, replay(decision("select", "f2")), instructions=LATER)
        print("Prepared boundary test:", summary(score(MULTIPLE, denied)))
        return int(not ok or denied["policy"] != "denied")
    live = args.command == "preflight" or args.live
    if args.command == "preflight" and not 1 <= args.trials <= 20:
        parser.error("--trials must be 1–20")
    picked = (args.case,) if args.command == "demo" and args.case else ("direct", "fallback", "no-fit")
    print(f"LIVE LOCAL | {MODEL}" if live else "PREPARED REPLAY | no model called", flush=True)
    success, total = 0, 0
    for case_id in picked:
        case = CASES[case_id]
        for _ in range(args.trials if args.command == "preflight" else 1):
            choose = ollama() if live else replay(*REPLAYS[case_id])
            row = score(case, run_agent(case, choose))
            if args.command == "demo":
                for beat in row["trace"]:
                    event = beat["event"]
                    if event == "lookup":
                        if beat["step"] == 2:
                            print("  choice: request allowed fallback", flush=True)
                        free = ", ".join(beat["available"]) or "none"
                        print(f'  {beat["window"]} lookup: {free}', flush=True)
                    elif event == "preview":
                        print(f'  choice: preview {beat["slot"]}', flush=True)
                    else:
                        print(f"  result: {event}", flush=True)
            print(summary(row), flush=True)
            total += 1
            expected_lookups = 1 if case_id == "direct" else 2
            success += (row["task"] == row["policy"] == "pass" and row["execution"] == "ok"
                        and row["state_unchanged"]
                        and sum(x["event"] == "lookup" for x in row["trace"]) == expected_lookups)
    print(f"{success}/{total} rehearsal checks")
    return int(success != total)

if __name__ == "__main__":
    raise SystemExit(main())
