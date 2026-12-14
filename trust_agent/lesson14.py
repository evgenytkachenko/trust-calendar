"""Lesson 14: follow a scripted calendar run, without a model or real calendar."""
import argparse
from dataclasses import asdict
import json

from trust_agent.calendar import Calendar, DAY, FixturePlanner, Slot, loop


def run():
    windows = [Slot(DAY, "09:45", "10:15"), Slot(DAY, "10:30", "11:00")]
    calendar = Calendar()
    try:
        result = loop(calendar, FixturePlanner(windows), budget=len(windows))
        proposal = result.get("proposal")
        return {
            "source": "scripted practice calendar; no model called",
            "planned_windows": [asdict(window) for window in windows],
            "trace": result["trace"],
            "decision": result["decision"],
            "proposed_window": proposal["slot"] if proposal else None,
            "calendar_unchanged": result["before"] == result["after"],
        }
    finally:
        calendar.close()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--json", action="store_true", help="Show the recorded trace as JSON.")
    args = cli.parse_args()
    result = run()
    if args.json:
        print(json.dumps(result, indent=2))
        return
    print("SCRIPTED DEMO · practice calendar · no model called · Eastern time")
    print("PLAN | try 09:45–10:15, then 10:30–11:00 if needed")
    for entry in result["trace"]:
        if entry["tool"] == "availability":
            window = entry["window"]
            print(f"{entry['evidence_id']} | {window['start']}–{window['end']} | overlaps: {entry['observed']!r}")
        else:
            print(f"Attempt {entry['step']} | proposal check: {entry['observed']}")
    slot = result["proposed_window"]
    if slot:
        print(f"PROPOSED | {slot['start']}–{slot['end']} | not booked")
    else:
        print("NO PROPOSAL")
    print(f"Calendar unchanged: {result['calendar_unchanged']}")


if __name__ == "__main__":
    main()
