"""Synthetic Lesson 2 sampling probe; never writes to the calendar."""
import argparse, collections, datetime as dt, json, subprocess, sys, urllib.request
from pathlib import Path
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from calendar_lab import core

MODEL="llama3.2:3b"
TODAY=dt.date(2026,12,7)
TARGET=TODAY+dt.timedelta(days=1)
TZ=core.zone("America/New_York")
NOW=dt.datetime.combine(TODAY,dt.time(12),TZ).astimezone(core.UTC)
BUSY=[(660,690),(900,930)]
CASES={
 "control":"Find me 45 minutes by 3 tomorrow.",
 "preference":"Find me 45 minutes tomorrow by 3 p.m. Late morning would be ideal, but any earlier time that works is fine.",
 "no_later":"I need 45 minutes tomorrow, ending no later than 3 p.m. Late morning would be ideal.",
 "soft_start":"Could you find 45 minutes tomorrow by 3 p.m.? I'd rather start around eleven, but earlier is okay.",
 "protected_start":"Find 45 minutes tomorrow by 3 p.m. I prefer to start after 11 a.m., but make that a preference, not a requirement.",
 "time_window":"Find me 45 minutes tomorrow after 10 a.m. and by 3 p.m. The closer to noon, the better.",
 "worded_time":"Tomorrow I need 45 minutes to finish a proposal. I need to wrap up by three in the afternoon. Late morning would be great.",
}
HARD={k:{"duration":45,"finish_by":"15:00","not_before":"10:00" if k=="time_window" else None,"after_last":False} for k in CASES}
FIELDS=("intent","date","duration","not_before","finish_by","buffer","after_last")
def infer(prompt,temp,seed):
    original=urllib.request.build_opener
    def wrapped(*args,**kwargs):
        opener=original(*args,**kwargs)
        original_open=opener.open
        def sample(req,**kw):
            assert req.full_url=="http://127.0.0.1:11434/api/chat"
            body=json.loads(req.data)
            opts=body["options"];opts["temperature"]=temp
            if seed is None: opts.pop("seed",None)
            else: opts["seed"]=seed
            req=urllib.request.Request(req.full_url,json.dumps(body).encode(),dict(req.header_items()),method=req.get_method())
            return original_open(req,**kw)
        opener.open=sample
        return opener
    with patch.object(urllib.request,"build_opener",wrapped):
        return core.model_parse(MODEL,prompt,TODAY)

def evaluate(k,raw,*,busy=None):
    busy=BUSY if busy is None else busy
    checked,corrections=core.independently_check(CASES[k],raw,TODAY)
    want=HARD[k]
    mismatched=[x for x in want if raw.get(x)!=want[x]]
    if raw.get("date")!=TARGET.isoformat():mismatched.append("date")
    blocks=[{"start":core.iso(core.local_stamp(TARGET,a,TZ)),"end":core.iso(core.local_stamp(TARGET,b,TZ))} for a,b in busy]
    try:
        d,start,end,duration,buffer,last=core.checked(checked,TODAY)
        ranges=core.slots(d,TZ,start,end,duration,buffer,last,blocks,NOW)
    except core.LabError as e:
        return {"normalized":checked,"corrections":corrections,"raw_violations":mismatched,"slots":[],"slot_pass":False,"app_error":str(e)}
    rendered=[(a.astimezone(TZ).strftime("%H:%M"),b.astimezone(TZ).strftime("%H:%M")) for a,b in ranges]
    deadline=core.local_stamp(TARGET,900,TZ)
    earliest=core.local_stamp(TARGET,600 if k=="time_window" else 540,TZ)
    ok=bool(ranges) and all(a>=earliest and b<=deadline and b-a==dt.timedelta(minutes=45) and
         a.astimezone(TZ).date()==TARGET and
         not any(x<b and y>a for x,y in [(core.parse_stamp(v["start"]),core.parse_stamp(v["end"])) for v in blocks]) for a,b in ranges)
    return {"normalized":checked,"corrections":corrections,"raw_violations":mismatched,"slots":rendered,"slot_pass":ok}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase")
    parser.add_argument("--cases",nargs="+",choices=CASES,default=list(CASES))
    parser.add_argument("--temps",nargs="+",type=float,default=[.6])
    parser.add_argument("--seeds",nargs="+",default=["11","23","42","73","89"])
    p=parser.parse_args()
    file=HERE/(p.phase+".jsonl")
    with file.open("x") as f:
        for k in p.cases:
            configs=[(0,42)]+[(t,None if n=="auto" else int(n)) for t in p.temps for n in p.seeds] if p.phase=="screen" else [(t,None if n=="auto" else int(n)) for t in p.temps for n in p.seeds]
            for t,n in configs:
                row={"case":k,"request":CASES[k],"model":MODEL,"today":TODAY.isoformat(),"timezone":TZ.key,"busy":BUSY,"temperature":t,"seed":n}
                try:
                    raw,trace=infer(CASES[k],t,n)
                    row.update(raw=raw,elapsed_ms=trace.get("ms"),**evaluate(k,raw))
                except (core.LabError,TypeError,KeyError,ValueError) as e:
                    row["error"]=str(e)
                f.write(json.dumps(row)+"\n");f.flush()
                print(k,t,n,[(x,row.get("raw",{}).get(x)) for x in ("intent","not_before","finish_by","after_last","duration","buffer")],row.get("slots",[]),row.get("slot_pass"),row.get("error",""),flush=True)
if __name__=="__main__":main()
