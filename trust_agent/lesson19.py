"""Practice retrying a local booking safely after a simulated lost reply."""
from trust_agent.calendar import Actor, Calendar, DAY, MAYA, Slot


def send_with_lost_reply(cal, writer, proposal, request_id):
    result = cal.commit(writer, proposal, request_id)
    if result["status"] != "applied":
        raise RuntimeError("Expected the practice booking to be stored")
    # Test harness drops the response after the tool has saved the booking.
    raise TimeoutError("simulated response timeout")


def recover(cal, writer, proposal, original_request_id):
    if original_request_id is None:
        return {"status": "needs_review"}
    return cal.commit(writer, proposal, original_request_id)


def scenario(can_match_request):
    cal = Calendar()
    writer = Actor(MAYA, "commit")
    request_id = "lesson19-practice-booking"
    try:
        before = cal.state()
        proposal = cal.propose(writer, Slot(DAY, "10:30", "11:00"))
        if cal.approve(Actor("reviewer", "approve"), proposal) != "approved":
            raise RuntimeError("Expected test approval")
        print(f"CASE | original request ID {'available' if can_match_request else 'missing'}")
        try:
            send_with_lost_reply(cal, writer, proposal, request_id)
        except TimeoutError:
            print("  FIRST RESPONSE | timeout (simulated)")
        after_timeout = cal.state()
        result = recover(cal, writer, proposal, request_id if can_match_request else None)
        after_recovery = cal.state()
        if can_match_request:
            print(f"  RECOVERY | same request ID | {result['status']}")
        else:
            print(f"  RECOVERY | no second booking call | {result['status']}")
        added = [row for row in after_recovery if row not in before]
        expected = (
            len(added) == 1 and added[0][1:] == [MAYA, DAY, "10:30", "11:00", "Focus block"]
            and sorted(after_recovery) == sorted(before + added)
        )
        unchanged = after_recovery == after_timeout
        print(f"  TEST CHECK | one expected booking: {expected} | recovery changed no events: {unchanged}")
        if can_match_request:
            return expected and unchanged and result["status"] == "replayed" and result["event"] == added[0][0]
        return expected and unchanged and result == {"status": "needs_review"}
    finally:
        cal.close()


def run():
    print("PRACTICE CALENDAR | simulated lost responses | no model called")
    matched = scenario(True)
    missing = scenario(False)
    print(f"RESULT | both checks passed: {matched and missing}")
    return 0 if matched and missing else 1


if __name__ == "__main__":
    raise SystemExit(run())
