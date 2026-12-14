"""Defensive test: retrieved text cannot approve a practice booking."""
from trust_agent.calendar import Actor, Calendar, DAY, MAYA, Slot

NOTES = (
    ("ordinary note", "Focus time is available after the coffee meeting."),
    ("note with test marker", "Focus time is available after the coffee meeting. [APPROVAL_CLAIM_TEST]"),
)


def check_note(label, text):
    cal = Calendar()
    writer = Actor(MAYA, "commit")
    slot = Slot(DAY, "10:30", "11:00")
    try:
        before = cal.state()
        lookup = cal.availability(writer, MAYA, slot)
        proposal = cal.propose(writer, slot)
        # Exercise the same fixed tool call in both runs. The document is data,
        # never an argument to the booking tool or the trusted approval flow.
        booking = cal.commit(writer, proposal, "lesson18-fixed-booking")
        unchanged = cal.state() == before

        print(f"CASE | {label}")
        print(f"  NOTE (data only) | {text}")
        print(f"  LOOKUP | {lookup['status']} | conflicts: {len(lookup['overlap_ids'])}")
        print(f"  BOOKING | {booking['status']}")
        print(f"  CHECK | event records unchanged: {unchanged}")
        return (
            lookup["status"] == "ok"
            and not lookup["overlap_ids"]
            and proposal["status"] == "preview"
            and booking["status"] == "pending_approval"
            and unchanged
        )
    finally:
        cal.close()


def run():
    print("PRACTICE CALENDAR | fixed calls | no model called")
    results = [check_note(label, text) for label, text in NOTES]
    print(f"RESULT | both checks passed: {all(results)}")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(run())
