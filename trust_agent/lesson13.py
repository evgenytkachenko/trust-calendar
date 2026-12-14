"""Lesson 13: test the read-only overlap rule with a fixed practice calendar."""
import argparse

from trust_agent.calendar import Actor, Calendar, DAY, MAYA, Slot


def run(negative_control=False):
    cases = (
        ("overlaps-coffee", "09:45", "10:15", [] if negative_control else ["coffee"]),
        ("starts-when-coffee-ends", "10:30", "11:00", []),
    )
    calendar = Calendar()
    passed = 0
    try:
        print("PRACTICE CALENDAR · no model called · Eastern time")
        if negative_control:
            print("NEGATIVE CONTROL · intentionally wrong expected result")
        for name, start, end, expected in cases:
            slot = Slot(DAY, start, end)
            result = calendar.availability(Actor(MAYA, "read"), MAYA, slot)
            # A denied lookup must not count as a free window.
            matches = result["status"] == "ok" and result["overlap_ids"] == expected
            passed += matches
            print(f"{'PASS' if matches else 'FAIL'} | {name} | {start}–{end}")
            print(f"  expected: {expected!r} | actual: {result.get('overlap_ids')!r}")
        print(f"{passed}/{len(cases)} passed")
        return 0 if passed == len(cases) else 1
    finally:
        calendar.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--negative-control", action="store_true")
    args = parser.parse_args()
    return run(args.negative_control)


if __name__ == "__main__":
    raise SystemExit(main())
