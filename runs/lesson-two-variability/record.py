"""Lesson 2: observe fresh local trials, then grade the saved results offline."""
import argparse
from datetime import time
import json
from pathlib import Path

import probe

CASE = "time_window"
SEEDS = (11, 23, 42, 73, 89)
BUSY = ((660, 690),)
REQUEST = probe.CASES[CASE]


def minutes(stamp):
    t = time.fromisoformat(stamp)
    return t.hour * 60 + t.minute


def slots_pass(row):
    """Use the exercise's expectations, not the model's interpreted constraints."""
    if row.get("error") or row.get("app_error") or not row.get("slots"):
        return False
    if row.get("normalized", {}).get("date") != probe.TARGET.isoformat():
        return False
    try:
        for start, end in row["slots"]:
            a, b = minutes(start), minutes(end)
            if (not 600 <= a < b <= 900 or b - a != 45
                    or any(a < busy_end and b > busy_start for busy_start, busy_end in BUSY)):
                return False
    except (TypeError, ValueError):
        return False
    return True


def print_trial(n, row):
    label = f"Trial {n} · seed {row['seed']}"
    if row.get("error"):
        print(f"{label} | Model call did not complete: {row['error']}", flush=True)
        return
    raw, used = row["raw"], row["normalized"]
    slots = ", ".join(f"{a}–{b}" for a, b in row["slots"]) or "none"
    print(f"{label} | Suggested slots: {slots}", flush=True)
    flag = "yes" if raw["after_last"] else "no"
    print(f"    Model: start {raw['not_before'] or 'none'}, finish {raw['finish_by'] or 'none'}, "
          f"buffer {raw['buffer']} min, after last meeting: {flag}", flush=True)
    print(f"    App used: buffer {used['buffer']} min; corrections: "
          + (", ".join(row["corrections"]) or "none"), flush=True)


def run(output, temperature):
    # This runner uses the same parser, rule checks, and scheduler as the browser.
    # Its clock and synthetic availability are fixed; it never writes calendar data.
    with output.open("x", encoding="utf-8") as stream:
        print(f"LIVE · {probe.MODEL} · temperature {temperature:g} · five trials")
        print(f"Request: {REQUEST}")
        print(f"Fixed calendar date: {probe.TARGET} ET; busy 11:00–11:30.",
              flush=True)
        for n, seed in enumerate(SEEDS, 1):
            row = {"trial": n, "seed": seed, "temperature": temperature,
                   "request": REQUEST, "model": probe.MODEL, "target": probe.TARGET.isoformat(),
                   "timezone": probe.TZ.key, "busy": BUSY}
            try:
                raw, span = probe.infer(REQUEST, temperature, seed)
                observed = probe.evaluate(CASE, raw, busy=BUSY)
                observed.pop("slot_pass", None)
                observed.pop("raw_violations", None)
                row.update(raw=raw, elapsed_ms=span["ms"], **observed)
            except (probe.core.LabError, TypeError, ValueError, KeyError) as e:
                row["error"] = str(e)
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            stream.flush()
            print_trial(n, row)
    print(f"Saved: {output}", flush=True)


def score(path):
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    if not records:
        raise ValueError("No trial rows to grade.")
    temperature = records[0]["temperature"]
    fixture = [list(pair) for pair in BUSY]
    if list(r["seed"] for r in records) != list(SEEDS[:len(records)]) or any(
        (r["request"], r["model"], r["target"], r["timezone"], r["busy"], r["temperature"])
        != (REQUEST, probe.MODEL, probe.TARGET.isoformat(), probe.TZ.key, fixture, temperature)
        for r in records
    ):
        raise ValueError("These rows do not share one Lesson 2 task and setting.")
    success = sum(slots_pass(r) for r in records)
    readable = [r["raw"] for r in records if isinstance(r.get("raw"), dict)
                and type(r["raw"].get("buffer")) is int]
    invented = sum(r["buffer"] > 0 for r in readable)
    distinct = len({json.dumps(r, sort_keys=True) for r in readable})
    print(f"OFFLINE EVAL · temperature {temperature:g} · no new model calls")
    print(f"App outcome:                 {success}/{len(records)} attempts passed the hard slot checks")
    print(f"Model added a buffer:        {invented}/{len(readable)} readable replies")
    print(f"Distinct raw interpretations: {distinct} across {len(readable)} readable replies")
    if len(readable) < len(records) or len(records) < len(SEEDS):
        print("Incomplete evidence: show the actual denominators; do not count missing replies as clean.")
    print("One request only. The slot check does not score closeness to noon.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    capture = actions.add_parser("run", help="Call local Llama and save five observed results")
    capture.add_argument("--temperature", type=float, choices=(0.0, 0.95), required=True)
    capture.add_argument("--output", required=True, type=Path)
    grade = actions.add_parser("score", help="Score recorded outputs without calling the model")
    grade.add_argument("files", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        if args.action == "run":
            run(args.output, args.temperature)
        else:
            for i, path in enumerate(args.files):
                if i:
                    print()
                score(path)
    except (OSError, ValueError, KeyError) as e:
        parser.exit(1, f"Lesson 2: {e}\n")


if __name__ == "__main__":
    main()
