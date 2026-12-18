"""Lesson 1: independently grade two meaningfully different requests."""
import argparse
import json
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path
from . import core
from .app import Service

CASES = (
    {"id":"A", "request":"Find me 45 minutes after 3 tomorrow.",
     "duration":45, "not_before":"15:00", "finish_by":None},
    {"id":"B", "request":"Find me 45 minutes by 3 tomorrow.",
     "duration":45, "not_before":None, "finish_by":"15:00"},
)
# Check the outcome using authored expectations, not the app's interpretation.
def grade(case, result, target, tz):
    from datetime import time
    def at(h,m):return datetime.combine(target,time(h,m),tz).astimezone(core.UTC)
    raw=result.get("interpretation")
    expected=dict(intent="find",date=target.isoformat(),duration=case["duration"],
                  not_before=case["not_before"],finish_by=case["finish_by"],buffer=0,after_last=False)
    shape=(isinstance(raw,dict) and set(raw)==set(expected)
           and type(raw["intent"]) is str
           and raw["intent"] in ("find","clarify","unsupported")
           and all(raw[k] is None or type(raw[k]) is str for k in ("date","not_before","finish_by"))
           and (raw["duration"] is None or type(raw["duration"]) is int)
           and type(raw["buffer"]) is int and type(raw["after_last"]) is bool)
    differences=[k for k,v in expected.items() if not shape or raw[k]!=v]
    options=result.get("options",[])
    violations=[]
    for option in options:
        try:
            a=datetime.fromisoformat(option["start"]); b=datetime.fromisoformat(option["end"])
            if (a.astimezone(tz).date()!=target or b-a!=timedelta(minutes=case["duration"])
                or a<at(9,0) or b>at(18,0)
                or (case["not_before"] and a<at(15,0))
                or (case["finish_by"] and b>at(15,0))
                or (a<at(17,0) and b>at(16,0))):
                violations.append("Outside intended date, duration, deadline, or availability.")
        except (ValueError,TypeError,KeyError):
            violations.append("Malformed timestamp.")
    return {"shape":"PASS" if shape else "FAIL",
            "raw_meaning":"PASS" if not differences else "FAIL",
            "differing_fields":differences,
            "final_slots":"PASS" if options and not violations else "FAIL",
            "slot_violations":violations if options else ["The exercise has room, but no slot was returned."]}

def run(model,demo_date=None):
    tz=core.zone("America/New_York")
    target=(demo_date or datetime.now(core.UTC).astimezone(tz).date())+timedelta(days=1)
    with tempfile.TemporaryDirectory(prefix="calendar-lesson-") as d:
        svc=Service(Path(d)/"lesson.sqlite3",model,demo_date=demo_date)
        svc.handle("/api/block",{"tz":tz.key,"date":target.isoformat(),"start":"16:00","end":"17:00"})
        rows=[]
        for case in CASES:
            result=svc.handle("/api/propose",{"tz":tz.key,"request":case["request"]})
            scores=grade(case,result,target,tz)
            shown=[{"start":r["start"],"end":r["end"],
                    "local":datetime.fromisoformat(r["start"]).astimezone(tz).strftime("%H:%M")+"–"+
                    datetime.fromisoformat(r["end"]).astimezone(tz).strftime("%H:%M")}
                   for r in result.get("options",[])]
            rows.append({"case":case,"raw":result.get("interpretation"),"validated":result.get("validated"),
                         "trace":result.get("trace"),"options":shown,"scores":scores})
    return {"source":"Captured live local Ollama run in a disposable sandbox",
            "timestamp":datetime.now(core.UTC).isoformat(),"target":target.isoformat(),"timezone":tz.key,
            "model":model,"busy":"16:00–17:00","cases":rows}

def replay_deadline(demo_date=None):
    """Use the actual saved B response with only its date aligned to tomorrow."""
    prefix="window.lessonOneCapture = "
    js=Path(__file__).with_name("capture.js").read_text().strip()
    if not js.startswith(prefix) or not js.endswith(";"):
        raise core.LabError("The Lesson 1 capture is unavailable.")
    capture=json.loads(js[len(prefix):-1])
    case=CASES[1]
    row=next((x for x in capture["cases"] if x["case"]==case),None)
    if not row or row["raw"]["not_before"]!="15:00" or row["raw"]["finish_by"] is not None:
        raise core.LabError("The saved reply does not contain the documented deadline mistake.")
    tz=core.zone("America/New_York")
    target=(demo_date or datetime.now(core.UTC).astimezone(tz).date())+timedelta(days=1)
    def observed(_model,_request,today):
        return {**row["raw"],"date":(today+timedelta(days=1)).isoformat()}, {
            "stage":"Load saved Llama reply (no inference)","ms":0}
    with tempfile.TemporaryDirectory(prefix="calendar-replay-") as d:
        svc=Service(Path(d)/"lesson.sqlite3",capture["model"],interpreter=observed,demo_date=demo_date)
        svc.handle("/api/block",{"tz":tz.key,"date":target.isoformat(),"start":"16:00","end":"17:00"})
        result=svc.handle("/api/propose",{"tz":tz.key,"request":case["request"]})
        result["scores"]=grade(case,result,target,tz)
        result["options"]=[{k:v for k,v in r.items() if k in ("start","end")} for r in result["options"]]
    return {**result,"request":case["request"],"mode":"saved_reply_replay","timezone":tz.key,
            "capture_model":capture["model"],"capture_date":capture["target"],"busy":"16:00–17:00"}


def raw_failure_reason(row):
    """Describe the observed mismatch without changing how the eval scores it."""
    scores = row["scores"]
    if scores["raw_meaning"] == "PASS":
        return ""
    if scores["shape"] != "PASS":
        return "Model response did not match the expected format."
    case, raw = row["case"], row["raw"]
    fields = list(scores["differing_fields"])
    reasons = []
    deadline = case["finish_by"]
    if (deadline and raw["not_before"] == deadline and raw["finish_by"] is None
            and {"not_before", "finish_by"}.issubset(fields)):
        reasons.append(f"Used {deadline} as a start time instead of a finish deadline.")
        fields = [field for field in fields if field not in ("not_before", "finish_by")]
    if "after_last" in fields and raw["after_last"] is True:
        reasons.append("Added ‘after my last meeting’ although the request did not ask for it.")
        fields.remove("after_last")
    if fields:
        reasons.append("Other mismatched fields: " + ", ".join(fields) + "." if reasons
                       else "Mismatched fields: " + ", ".join(fields) + ".")
    return " ".join(reasons)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model",choices=core.MODELS,default=core.MODELS[0])
    p.add_argument("--capture",type=Path,help="Write a JavaScript capture for the offline workshop.")
    p.add_argument("--require-raw",action="store_true",help="Also fail when raw model meaning differs.")
    p.add_argument("--demo-date",type=date.fromisoformat,help="Treat YYYY-MM-DD as today for the practice eval")
    args=p.parse_args()
    result=run(args.model,args.demo_date)
    if args.capture:
        args.capture.write_text("window.lessonOneCapture = "+json.dumps(result,ensure_ascii=False,indent=2)+";\n")
    for row in result["cases"]:
        s=row["scores"]
        print(f"{row['case']['id']} {row['case']['request']} | shape {s['shape']} | raw {s['raw_meaning']} | slots {s['final_slots']}")
        if reason := raw_failure_reason(row):
            print(f"  Why raw failed: {reason}")
    return int(any(r["scores"]["final_slots"]!="PASS" or (args.require_raw and r["scores"]["raw_meaning"]!="PASS") for r in result["cases"]))

if __name__=="__main__":
    raise SystemExit(main())
