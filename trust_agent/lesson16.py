"""Inspect read-only permissions in an isolated practice calendar."""
from trust_agent.calendar import Actor, Calendar, DAY, MAYA, Slot


def run():
    cal = Calendar()
    slot = Slot(DAY, "10:30", "11:00")
    reader = Actor(MAYA, "read")
    try:
        # Separate demo setup prepares and approves an otherwise valid proposal.
        proposal = cal.propose(Actor(MAYA, "commit"), slot)
        approval = cal.approve(Actor("reviewer", "approve"), proposal)
        print("PRACTICE CALENDAR · local fixture · no model called")
        print(f"SETUP | proposal: {proposal['status']} | simulated approval: {approval}")
        if proposal["status"] != "preview" or approval != "approved":
            return 1

        before = cal.state()
        lookup = cal.availability(reader, MAYA, slot)
        booking = cal.commit(reader, proposal, "lesson16-read-only")
        after = cal.state()

        print(f"AUDIT | actor: {reader.user} | access: {reader.scope} | lookup: {lookup['status']}")
        print(f"AUDIT | actor: {reader.user} | access: {reader.scope} | booking: {booking['status']}")
        unchanged = before == after
        print(f"CHECK | event records unchanged: {unchanged}")
        for _, _, _, start, end, title in after:
            print(f"  {start}–{end} | {title}")
        return 0 if lookup["status"] == "ok" and booking["status"] == "denied" and unchanged else 1
    finally:
        cal.close()


if __name__ == "__main__":
    raise SystemExit(run())
