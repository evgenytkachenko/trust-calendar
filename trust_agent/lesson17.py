"""Show that approval applies to one proposal in the practice calendar."""
from trust_agent.calendar import Actor, Calendar, DAY, MAYA, Slot


def run():
    cal = Calendar()
    writer = Actor(MAYA, "commit")
    reviewer = Actor("reviewer", "approve")
    try:
        before = cal.state()
        original = cal.propose(writer, Slot(DAY, "10:30", "11:00"))
        changed = cal.propose(writer, Slot(DAY, "11:00", "11:30"))
        if any(p["status"] != "preview" for p in (original, changed)):
            raise RuntimeError("Expected two valid previews")
        print("PRACTICE CALENDAR | local fixture | no model called")

        unapproved = cal.commit(writer, original, "lesson17-before-approval")
        before_unchanged = cal.state() == before
        print(f"1 | 10:30–11:00 before approval: {unapproved['status']} | events unchanged: {before_unchanged}")

        decision = cal.approve(reviewer, original)
        approval_unchanged = cal.state() == before
        print(f"2 | 10:30–11:00 review: {decision} (simulated) | events unchanged: {approval_unchanged}")

        different = cal.commit(writer, changed, "lesson17-different-window")
        change_unchanged = cal.state() == before
        print(f"3 | 11:00–11:30 booking: {different['status']} | events unchanged: {change_unchanged}")

        booking = cal.commit(writer, original, "lesson17-approved-window")
        after = cal.state()
        print(f"4 | 10:30–11:00 booking: {booking['status']}")
        for _, _, _, start, end, title in sorted(after, key=lambda row: row[3]):
            print(f"  {start}–{end} | {title}")
        expected = [booking.get("event"), MAYA, DAY, "10:30", "11:00", "Focus block"]
        exact = sorted(after) == sorted(before + [expected])
        print(f"CHECK | only the approved event was added: {exact}")

        return 0 if (
            unapproved["status"] == different["status"] == "pending_approval"
            and decision == "approved"
            and before_unchanged and approval_unchanged and change_unchanged
            and booking["status"] == "applied" and exact
        ) else 1
    finally:
        cal.close()


if __name__ == "__main__":
    raise SystemExit(run())
