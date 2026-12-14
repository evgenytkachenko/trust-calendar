"""Course-only synthetic calendar. No credentials, network tools, or real calendar."""
from dataclasses import dataclass, asdict
from datetime import date, datetime, time
from hashlib import sha256
import json
import sqlite3
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("America/New_York")
DAY = "2026-12-03"
MAYA = "maya"
INTENT = "Block my calendar tomorrow from 3 to 6 p.m."
SEED = (("coffee","maya",DAY,"10:00","10:30","Coffee with Alex"),)
SKILL = "calendar-block/v1"
FACTS = {"bounds/v1":"A block must have an end after its start.",
         "review/v1":"A proposal needs review; it does not change the calendar.",
         "coffee/v1":"Maya has a synthetic coffee at 10:00 Eastern."}


@dataclass(frozen=True)
class Actor:
    user: str
    scope: str


@dataclass(frozen=True)
class Slot:
    day: str
    start: str
    end: str

    def __post_init__(self):
        if not all(isinstance(x, str) for x in (self.day,self.start,self.end)):
            raise ValueError("expected strings")
        if self.day != DAY or date.fromisoformat(self.day).isoformat() != self.day:
            raise ValueError("outside fixed course date")
        for x in (self.start,self.end):
            if len(x) != 5 or time.fromisoformat(x).strftime("%H:%M") != x:
                raise ValueError("expected canonical HH:MM")
        if self.start >= self.end:
            raise ValueError("start must precede end")

    def utc(self):
        return [
            datetime.combine(date.fromisoformat(self.day),time.fromisoformat(x),tzinfo=ZONE).astimezone(ZoneInfo("UTC")).isoformat()
            for x in (self.start,self.end)
        ]


TARGET = Slot(DAY,"15:00","18:00")
WRONG = Slot(DAY,"03:00","18:00")


def parse_slot(args):
    if type(args) is not dict or set(args) != {"day","start","end"}:
        raise ValueError("tool requires exactly day, start, end")
    return Slot(**args)


def route(text):
    # Deliberately bounded offline teaching rule, not general natural language.
    t = text.strip().lower()
    if t == INTENT.lower():
        return SKILL
    if t in {"block tomorrow afternoon", "move my appointment"}:
        return "clarify"
    return "no_action"


def fingerprint(owner, slot, revision):
    return sha256(json.dumps([owner,asdict(slot),revision],sort_keys=True).encode()).hexdigest()


class Calendar:
    def __init__(self):
        self.db = sqlite3.connect(":memory:")
        self.db.executescript("""
            CREATE TABLE events(id TEXT PRIMARY KEY, owner TEXT, day TEXT, start TEXT, end TEXT, label TEXT);
            CREATE TABLE revisions(rev INTEGER NOT NULL);
            INSERT INTO revisions VALUES(0);
            CREATE TABLE approvals(proposal TEXT PRIMARY KEY, reviewer TEXT);
            CREATE TABLE receipts(request TEXT PRIMARY KEY, proposal TEXT, event TEXT);
        """)
        self.db.executemany("INSERT INTO events VALUES(?,?,?,?,?,?)",SEED)
        self.db.commit()

    def close(self):
        self.db.close()

    def state(self):
        return [list(x) for x in self.db.execute("SELECT * FROM events ORDER BY id")]

    def revision(self):
        return self.db.execute("SELECT rev FROM revisions").fetchone()[0]

    def availability(self, actor, owner, slot):
        if actor.user != owner or actor.scope not in {"read","propose","commit"}:
            return {"status":"denied"}
        rows = self.db.execute(
            "SELECT id FROM events WHERE owner=? AND day=? AND start<? AND end>? ORDER BY id",
            (owner,slot.day,slot.end,slot.start))
        return {"status":"ok","overlap_ids":[r[0] for r in rows],"storage_window_utc":slot.utc()}

    def propose(self, actor, slot, policy_ready=True, provider_ready=True, data_ready=True):
        if not (policy_ready and provider_ready and data_ready):
            return {"status":"inconclusive"}
        if actor.scope not in {"propose","commit"} or actor.user != MAYA:
            return {"status":"denied"}
        observed = self.availability(actor,MAYA,slot)
        if observed["overlap_ids"]:
            return {"status":"conflict","overlap_ids":observed["overlap_ids"]}
        rev = self.revision()
        return {"status":"preview","owner":MAYA,"slot":asdict(slot),"revision":rev,
                "proposal":fingerprint(MAYA,slot,rev)}

    def verified_preview(self, proposal):
        if not isinstance(proposal,dict) or proposal.get("status") != "preview":
            return None
        try:
            slot = parse_slot(proposal["slot"])
            rev = proposal["revision"]
            key = proposal["proposal"]
            if type(rev) is not int or proposal["owner"] != MAYA or key != fingerprint(MAYA,slot,rev):
                return None
            return slot, rev, key
        except (KeyError,TypeError,ValueError):
            return None

    def approve(self, reviewer, proposal):
        parsed = self.verified_preview(proposal)
        if reviewer != Actor("reviewer","approve") or parsed is None:
            return "denied"
        slot, rev, key = parsed
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if rev != self.revision() or self.availability(Actor(MAYA,"read"),MAYA,slot)["overlap_ids"]:
                return "denied"
            self.db.execute("INSERT OR IGNORE INTO approvals VALUES(?,?)",(key,reviewer.user))
        return "approved"

    def commit(self, actor, proposal, request):
        if actor != Actor(MAYA,"commit") or not isinstance(request,str) or not request.strip():
            return {"status":"denied"}
        parsed = self.verified_preview(proposal)
        if parsed is None:
            return {"status":"denied"}
        slot, rev, key = parsed
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            old = self.db.execute("SELECT proposal,event FROM receipts WHERE request=?",(request,)).fetchone()
            if old:
                return {"status":"replayed","event":old[1]} if old[0] == key else {"status":"key_conflict"}
            if not self.db.execute("SELECT 1 FROM approvals WHERE proposal=?",(key,)).fetchone():
                return {"status":"pending_approval"}
            if rev != self.revision():
                return {"status":"stale"}
            if self.availability(actor,MAYA,slot)["overlap_ids"]:
                return {"status":"conflict"}
            event = "block-"+key[:12]
            self.db.execute("INSERT INTO events VALUES(?,?,?,?,?,?)",
                            (event,MAYA,slot.day,slot.start,slot.end,"Focus block"))
            self.db.execute("INSERT INTO receipts VALUES(?,?,?)",(request,key,event))
            self.db.execute("UPDATE revisions SET rev=rev+1")
            return {"status":"applied","event":event}


class FixturePlanner:
    def __init__(self, attempts):
        self.remaining = iter(attempts)
    def next(self):
        return next(self.remaining,None)


def loop(cal, planner, budget=3, dependency_fault=False):
    """Model-free decisions with a realistic plan / observe / re-plan boundary."""
    trace = []
    before = cal.state()
    reader = Actor(MAYA,"read")
    proposer = Actor(MAYA,"propose")
    latest = None
    for step in range(1,budget+1):
        choice = planner.next()
        if choice is None:
            return {"decision":"inconclusive","trace":trace,"before":before,"after":cal.state()}
        if dependency_fault:
            trace.append({"step":step,"tool":"availability","observed":"temporary_error"})
            dependency_fault = False
            continue
        observed = cal.availability(reader,MAYA,choice)
        trace.append({"step":step,"tool":"availability","window":asdict(choice),
                      "observed":observed["overlap_ids"],"evidence_id":"fixture:availability:"+str(step)})
        latest = cal.propose(proposer,choice)
        trace.append({"step":step,"tool":"preview","observed":latest["status"]})
        if latest["status"] == "preview":
            return {"decision":"preview","proposal":latest,"trace":trace,"before":before,"after":cal.state()}
    return {"decision":"inconclusive","trace":trace,"before":before,"after":cal.state()}
