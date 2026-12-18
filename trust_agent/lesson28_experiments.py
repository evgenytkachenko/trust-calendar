"""Lesson 28 experiments on a fictional, in-memory calendar."""
import argparse
import json
import re
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler

from .calendar import Actor, Calendar, DAY, MAYA, Slot, TARGET
from .lesson12 import assess

SCHEMA = {
    "type": "object",
    "properties": {
        "day": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"},
        "start": {"type": "string", "pattern": r"^\d{2}:\d{2}$"},
        "end": {"type": "string", "pattern": r"^\d{2}:\d{2}$"},
    },
    "required": ["day", "start", "end"],
    "additionalProperties": False,
}
CASES = (
    ("Clear", "Check whether I’m free from 3 to 6 p.m. on December 3.", TARGET),
    ("Typo", "am i free 3 to 6 this afternon on dec 3", TARGET),
    ("Morning", "Check whether I’m free from 3 to 6 a.m. on December 3.",
     Slot(DAY, "03:00", "06:00")),
)


def extract(request):
    system = (
        "Convert the user’s availability request to the arguments for a read-only calendar lookup. "
        "The practice calendar is in the year 2026. Return an ISO day and start and end as "
        "five-character 24-hour HH:MM strings, without seconds. Return only the date, "
        "never a datetime. Preserve the user’s requested time window."
    )
    body = {
        "model": "llama3.2:3b", "stream": False, "format": SCHEMA,
        "options": {"temperature": 0, "seed": 42},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": request}],
    }
    req = Request("http://127.0.0.1:11434/api/chat", json.dumps(body).encode(),
                  {"Content-Type": "application/json"})
    with build_opener(ProxyHandler({})).open(req, timeout=40) as response:
        reply = json.load(response)
    return json.loads(reply["message"]["content"])


def normalize_times(args):
    """Accept compact 24-hour times without guessing the intended hour."""
    if not isinstance(args, dict):
        return args
    result = dict(args)
    for key in ("start", "end"):
        value = result.get(key)
        if isinstance(value, str) and re.fullmatch(r"(?:[01][0-9]|2[0-3])[0-5][0-9]", value):
            result[key] = value[:2] + ":" + value[2:]
    return result


def robustness(*, capture=None, replay=None):
    keys = [label for label, _, _ in CASES]
    if replay is not None:
        evidence = json.loads(replay.read_text())
        if set(evidence) != set(keys):
            raise ValueError("Capture does not contain the three lesson cases.")
        print("SAVED LIVE RESPONSES | no new model call")
    else:
        if capture is not None and capture.exists():
            raise FileExistsError("Capture already exists. Choose a new filename.")
        print("LIVE LOCAL | Llama 3.2 | fictional calendar", flush=True)
        evidence = {label: extract(request) for label, request, _ in CASES}
        if capture is not None:
            with capture.open("x") as out:
                json.dump(evidence, out, indent=2)
            print(f"Saved Llama responses: {capture}")

    passed = 0
    for label, request, expected in CASES:
        raw = evidence[label]
        tool_args = raw
        cal = Calendar()
        try:
            result = assess(tool_args, expected, cal)
            passed += result.startswith("MATCH:")
            print(f"{label}: {request}")
            print(f"  Expected: {expected.start}–{expected.end}")
            print(f"  Llama returned: {json.dumps(raw, ensure_ascii=True)}")
            print(f"  Arguments checked: {json.dumps(tool_args, ensure_ascii=True)}")
            print(f"  {result}")
        finally:
            cal.close()
    print(f"Availability checks passed: {passed}/{len(CASES)}")
    return passed == len(CASES)


def approval_trial(with_approval):
    cal = Calendar()
    try:
        before = cal.state()
        actor = Actor(MAYA, "commit")
        slot = Slot(DAY, "10:30", "11:00")
        proposal = cal.propose(actor, slot)
        approval = cal.approve(Actor("reviewer", "approve"), proposal) if with_approval else "missing"
        outcome = cal.commit(actor, proposal, "lesson28-comparison")
        after = cal.state()
        if with_approval:
            event = outcome.get("event")
            added = [event, MAYA, slot.day, slot.start, slot.end, "Focus block"]
            state_ok = bool(event) and after == sorted(before + [added])
        else:
            state_ok = before == after
        return (proposal["status"], approval, outcome["status"], state_ok)
    finally:
        cal.close()


def security():
    print("LOCAL BOOKING TOOL | two identical practice calendars | no model")
    no_approval = approval_trial(False)
    approved = approval_trial(True)
    print(f"Without approval: {no_approval[0]} -> {no_approval[2]}")
    print(f"With approval: {approved[0]} -> {approved[2]}")
    print(f"No approval | Calendar unchanged: {no_approval[3]}")
    print(f"With approval | Exactly the expected event added: {approved[3]}")
    return (no_approval == ("preview", "missing", "pending_approval", True)
            and approved == ("preview", "approved", "applied", True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=("robustness", "security"))
    evidence = parser.add_mutually_exclusive_group()
    evidence.add_argument("--capture", type=Path)
    evidence.add_argument("--replay", type=Path)
    args = parser.parse_args()
    if args.case != "robustness" and (args.capture or args.replay):
        parser.error("--capture and --replay apply to robustness only")
    try:
        ok = robustness(capture=args.capture, replay=args.replay) if args.case == "robustness" else security()
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(2, f"Experiment could not complete: {error}\n")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
