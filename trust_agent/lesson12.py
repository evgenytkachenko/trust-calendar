"""Offline Lesson 12: check prepared calendar arguments before a read-only lookup."""
from dataclasses import asdict

from trust_agent.calendar import Actor, Calendar, MAYA, TARGET, WRONG, parse_slot


def assess(args, expected, calendar):
    try:
        slot = parse_slot(args)
    except ValueError as error:
        return f"REJECTED: {error}"
    if slot != expected:
        return "VALID ARGUMENTS, WRONG WINDOW: lookup skipped"
    result = calendar.availability(Actor(MAYA, "read"), MAYA, slot)
    return f"MATCH: availability lookup returned {result['status']}"


def main():
    calendar = Calendar()
    try:
        before = calendar.state()
        print("PREPARED EXAMPLES · no model called · practice calendar")
        for label, args in (
            ("Free text", "December 3, 3 to 6 p.m."),
            ("15:00 to 18:00", asdict(TARGET)),
            ("03:00 to 18:00", asdict(WRONG)),
        ):
            print(f"{label}: {assess(args, TARGET, calendar)}")
        print(f"Calendar unchanged: {before == calendar.state()}")
    finally:
        calendar.close()


if __name__ == "__main__":
    main()
