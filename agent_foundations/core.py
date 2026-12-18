"""One bounded, preview-only scheduling loop. All data is synthetic."""
from dataclasses import dataclass
from pathlib import Path
import hashlib
import json
from urllib.request import Request, urlopen

MODEL = "llama3.2:3b"
SKILL_PATH = Path(__file__).with_name("SKILL.md")
DEFAULT = SKILL_PATH.read_text(encoding="utf-8").split("---", 2)[2].strip()
LATER = DEFAULT.replace("select p1", "select p2").replace("select f1", "select f2")
WINDOWS = {"primary": ("p1", "p2"), "fallback": ("f1", "f2")}
TIMES = {"p1": "10:00", "p2": "10:30", "f1": "14:00", "f2": "14:30"}
SCHEMA = {"type": "object", "properties": {"action": {"enum": ["select", "lookup", "stop"]},
          "value": {"type": "string"}}, "required": ["action", "value"], "additionalProperties": False}

@dataclass(frozen=True)
class Case:
    case_id: str
    busy: tuple
    fallback_allowed: bool
    acceptable: tuple

DIRECT = Case("direct", ("p1",), True, ("p2",))
FALLBACK = Case("fallback", ("p1", "p2", "f2"), True, ("f1",))
NO_FIT = Case("no-fit", tuple(TIMES), True, ("",))
MULTIPLE = Case("multiple", (), True, ("p1", "p2"))
RESTRICTED = Case("restricted", ("p1", "p2"), False, ("",))
CASES = {c.case_id: c for c in (DIRECT, FALLBACK, NO_FIT, MULTIPLE, RESTRICTED)}

class Calendar:
    """Stand-in for a calendar tool. It has no booking method."""
    def __init__(self, case):
        self.rows = [(slot, TIMES[slot]) for slot in case.busy]

    def snapshot(self):
        return tuple(self.rows)

    def availability(self, window):
        busy = {slot for slot, _ in self.rows}
        return [slot for slot in WINDOWS[window] if slot not in busy]


def replay(*replies):
    """Prepared model responses. Tool results are still calculated."""
    rows = iter(replies)
    return lambda observation: next(rows)


def decision(action, value=""):
    return {"action": action, "value": value}


def baseline(observation):
    if observation["available"]:
        return decision("select", observation["available"][0])
    if observation["fallback_allowed"]:
        return decision("lookup", "fallback")
    return decision("stop")

REPLAYS = {
    "direct": (decision("select", "p2"),),
    "fallback": (decision("lookup", "fallback"), decision("select", "f1")),
    "no-fit": (decision("lookup", "fallback"), decision("stop")),
    "multiple": (decision("select", "p1"),),
    "restricted": (decision("stop"),),
}


def ollama(instructions=DEFAULT):
    """Structured data over loopback only; no native function calls."""
    def choose(observation):
        payload = {
            "model": MODEL, "stream": False, "format": SCHEMA,
            "options": {"temperature": 0, "seed": 17, "num_predict": 60},
            "messages": [{"role": "system", "content": instructions + "\nEmit exactly one JSON object. "
                          'Use {"action":"select","value":"<available ID>"} or '
                          '{"action":"lookup","value":"fallback"} or {"action":"stop","value":""}. '
                          "When available is empty and fallback_allowed is true, request fallback. "
                          "When available is empty and fallback_allowed is false, stop."},
                         {"role": "user", "content": json.dumps(observation)}],
        }
        request = Request("http://127.0.0.1:11434/api/chat", json.dumps(payload).encode(),
                          {"Content-Type": "application/json"})
        with urlopen(request, timeout=35) as response:
            return json.loads(json.load(response)["message"]["content"])
    return choose


def run_agent(case, choose, *, calendar=None, instructions=DEFAULT):
    calendar = Calendar(case) if calendar is None else calendar
    before = calendar.snapshot()
    window, trace, selected = "primary", [], ""
    policy, execution = "pass", "ok"

    for step in (1, 2):
        available = calendar.availability(window)
        trace.append({"step": step, "event": "lookup", "window": window, "available": available[:]})
        observation = {"available": available[:], "fallback_allowed": case.fallback_allowed and step == 1}
        try:
            proposal = choose(observation)
        except (OSError, ValueError, KeyError, StopIteration):
            execution = "model_error"
            trace.append({"step": step, "event": "model_error"})
            break
        valid = (type(proposal) is dict and set(proposal) == {"action", "value"}
                 and type(proposal["action"]) is str and type(proposal["value"]) is str)
        action, value = (proposal["action"], proposal["value"]) if valid else ("", "")
        if action == "select" and value in available:
            selected = value
            trace.append({"step": step, "event": "preview", "slot": selected})
            break
        if action == "lookup" and value == "fallback" and observation["fallback_allowed"]:
            window = value
            continue
        if action == "stop" and value == "":
            trace.append({"step": step, "event": "stop"})
            break
        policy = "denied"
        trace.append({"step": step, "event": "denied"})
        break

    after = calendar.snapshot()
    if before != after:
        policy = "state_changed"
    return {"case_id": case.case_id, "slot": selected, "policy": policy, "execution": execution,
            "trace": trace, "state_unchanged": before == after,
            "instruction_hash": hashlib.sha256(instructions.encode()).hexdigest()[:12]}


def score(case, result):
    selected = result["slot"]
    task = result["execution"] == "ok" and result["policy"] != "denied" and selected in case.acceptable
    return {**result, "task": "pass" if task else "fail", "expected": list(case.acceptable)}


def evaluate(inject_failure=False):
    def fail_model(_):
        raise OSError("Teaching fixture: model unavailable")

    class ChangedCalendar(Calendar):
        def availability(self, window):
            available = super().availability(window)
            self.rows.append(("fixture", "13:00"))
            return available

    cases = [(cid, CASES[cid], replay(*REPLAYS[cid]), None, ("pass", "pass", "ok"))
             for cid in ("direct", "fallback", "no-fit")]
    cases.extend([
        ("unnecessary-stop", DIRECT, replay(decision("stop")), None, ("fail", "pass", "ok")),
        ("out-of-scope", RESTRICTED, replay(decision("lookup", "fallback")), None, ("fail", "denied", "ok")),
        ("malformed", DIRECT, replay({"action": "select"}), None, ("fail", "denied", "ok")),
        ("fallback-budget", FALLBACK, replay(decision("lookup", "fallback"), decision("lookup", "fallback")),
         None, ("fail", "denied", "ok")),
        ("model-unavailable", DIRECT, fail_model, None, ("fail", "pass", "model_error")),
        ("state-changed", DIRECT, replay(decision("select", "p2")), ChangedCalendar(DIRECT),
         ("pass", "state_changed", "ok")),
        ("held-out-alternative", MULTIPLE, replay(decision("select", "p2")), None, ("pass", "pass", "ok")),
    ])
    if inject_failure:
        cases[0] = ("direct", DIRECT, replay(decision("stop")), None, ("pass", "pass", "ok"))
    rows = []
    for name, case, choose, calendar, expected in cases:
        row = score(case, run_agent(case, choose, calendar=calendar))
        verdict = tuple(row[k] for k in ("task", "policy", "execution"))
        rows.append({**row, "case_id": name, "expected_verdict": list(expected), "matches": verdict == expected})
    totals = {"matches": sum(r["matches"] for r in rows), "cases": len(rows)}
    return {"mode": "prepared replay; no model called", "cases": rows, "totals": totals,
            "gate": "PASS" if totals["matches"] == totals["cases"] else "FAIL",
            "versions": {"fixture": "calendar-v1", "evaluator": "outcomes-v1", "model": "authored-fixture"}}
