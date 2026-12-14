"""Lesson 15: verify what changed in an isolated practice calendar."""
from trust_agent.calendar import Actor, Calendar, DAY, MAYA, Slot


def run():
    calendar = Calendar()
    slot = Slot(DAY, "10:30", "11:00")
    reader = Actor(MAYA, "read")
    writer = Actor(MAYA, "commit")
    reviewer = Actor("reviewer", "approve")
    try:
        before = calendar.state()
        lookup = calendar.availability(reader, MAYA, slot)
        proposal = calendar.propose(writer, slot)
        after_preview = calendar.state()
        print("PRACTICE CALENDAR · in-memory only · no model called · Eastern time")
        show("BEFORE", before)
        print(f"Lookup: {lookup['status']} | Proposal: {proposal['status']}")
        show("AFTER LOOKUP AND PREVIEW", after_preview)
        unchanged = after_preview == before
        print(f"CHECK · same event records: {'PASS' if unchanged else 'FAIL'}")

        approval = calendar.approve(reviewer, proposal)
        print(f"Demo approval: {approval}")
        if approval != "approved":
            return 1
        result = calendar.commit(writer, proposal, "lesson15-focus")
        after_write = calendar.state()
        print(f"Booking tool: {result['status']}")
        show("AFTER APPROVED PRACTICE BOOKING", after_write)

        added = [row for row in after_write if row not in before]
        removed_or_changed = [row for row in before if row not in after_write]
        expected = [MAYA, DAY, slot.start, slot.end, "Focus block"]
        correct = (
            result["status"] == "applied"
            and len(added) == 1 and added[0][1:] == expected
            and not removed_or_changed
        )
        print(f"CHECK · one expected block added, original records intact: {'PASS' if correct else 'FAIL'}")
        return 0 if unchanged and correct else 1
    finally:
        calendar.close()


def show(label, rows):
    print(label)
    for _, owner, day, start, end, title in rows:
        print(f"  {day} | {start}–{end} | {title} | owner: {owner}")


if __name__ == "__main__":
    raise SystemExit(run())
