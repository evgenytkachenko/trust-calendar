"""Privacy-first local calendar: CLI python -m calendar_lab.app."""
import argparse, json, os, secrets, threading, time, webbrowser
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from . import core as c

ROOT=Path(__file__).parent
ACTIONS=("/api/lesson-one/replay","/api/week","/api/block","/api/propose","/api/confirm","/api/remove-block","/api/reset")
class Service:
    def __init__(self,path,model,interpreter=c.model_parse):
        self.path=path; self.model=model; self.interpreter=interpreter
        self.lock=threading.Lock()
        self.proposals={}
        c.init_db(path)
    def handle(self,route,data):
        with self.lock:
            return self.request(route,data)
    def request(self,route,data):
        if route in ("/api/remove-block","/api/reset"):
            if data.get("confirmed") is not True:
                raise c.LabError("Confirm the cleanup before removing anything.")
            removed = (c.reset_calendar(self.path) if route=="/api/reset" else
                       c.remove_block(self.path,data.get("id"),data.get("start"),data.get("end")))
            self.proposals.clear()
            return {"removed":removed,"scope":"local sandbox only"}
        if route=="/api/confirm":
            key=data.get("token")
            if not isinstance(key,str): raise c.LabError("Choose a proposed slot first.")
            self.proposals={k:v for k,v in self.proposals.items() if v[0]>time.monotonic()}
            proposal=self.proposals.pop(key,None)
            if proposal is None: raise c.LabError("That proposal expired or was already used. Ask again.")
            _,a,b,lo,hi,tz,buf,last=proposal
            title=data.get("title","Focus time")
            if not isinstance(title,str) or not 1<=len(title.strip())<=80: raise c.LabError("Use a short local event title.")
            rows=c.stored(self.path,lo,hi)
            # The local calendar may have changed since the proposal. Recheck before saving.
            intervals=[(c.parse_stamp(r["start"]),c.parse_stamp(r["end"])+timedelta(minutes=buf)) for r in rows]
            if any(x<b and y>a for x,y in intervals) or (last and any(y>a for _,y in intervals)):
                raise c.LabError("Availability changed. Ask for a new proposal.")
            event=c.save_block(self.path,a,b,title.strip(),datetime.now(c.UTC))
            self.proposals.clear()
            return {"id":event,"start":c.iso(a),"end":c.iso(b),"saved_to":"local only"}
        tz=c.zone(data.get("tz"))
        today=datetime.now(c.UTC).astimezone(tz).date()
        if route=="/api/week":
            first=c.day(data.get("date"))
            if abs((first-today).days)>90: raise c.LabError("View a week within 90 days of today.")
            lo,hi=c.bounds(first,tz,7)
            return {"busy":c.stored(self.path,lo,hi),"local_only":True}
        if route=="/api/block":
            d=c.day(data.get("date"))
            if not today<=d<=today+timedelta(days=30): raise c.LabError("Choose a day in the next 30 days.")
            lo,hi=c.minutes(data.get("start"),None),c.minutes(data.get("end"),None)
            if lo is None or hi is None or hi<=lo: raise c.LabError("Choose an end time after the start time.")
            a,b=c.local_stamp(d,lo,tz),c.local_stamp(d,hi,tz)
            ident=c.save_block(self.path,a,b,"Busy",datetime.now(c.UTC),source="manual")
            self.proposals.clear()
            return {"id":ident,"start":c.iso(a),"end":c.iso(b),"saved_to":"local only"}
        if route!="/api/propose": raise c.LabError("Unknown action.")
        request=data.get("request")
        if not isinstance(request,str) or not 4<=len(request.strip())<=420: raise c.LabError("Enter a short scheduling request.")
        raw,span=self.interpreter(self.model,request,today)
        try:
            validated,corrected=c.independently_check(request,raw,today)
            d,start,end,duration,buffer,last=c.checked(validated,today)
        except c.LabError as e:
            return {"interpretation":raw,"trace":[span],"needs_clarification":str(e),"options":[]}
        policy={"stage":"Cross-check explicit wording","ms":0,"adjustments":corrected}
        lo,hi=c.bounds(d,tz)
        t0=time.monotonic()
        rows=c.stored(self.path,lo,hi)
        availability={"stage":"Read calendar availability","ms":round((time.monotonic()-t0)*1000),"busy_intervals":len(rows)}
        t0=time.monotonic()
        options=[]
        self.proposals.clear()
        for a,b in c.slots(d,tz,start,end,duration,buffer,last,rows,datetime.now(c.UTC)):
            token=secrets.token_urlsafe(24)
            self.proposals[token]=(time.monotonic()+300,a,b,lo,hi,tz,buffer,last)
            options.append({"start":c.iso(a),"end":c.iso(b),"token":token})
        return {"interpretation":raw,"validated":validated,"options":options,"trace":[span,policy,availability,
                {"stage":"Check conflicts and bounds","ms":round((time.monotonic()-t0)*1000),"options":len(options)}],
                "note":"Proposed only; no calendar was changed."}

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*unused): pass
    def allowed(self):
        return self.headers.get("Host") in ("127.0.0.1:"+str(self.server.server_port),"localhost:"+str(self.server.server_port))
    def respond(self,code,value,mime="application/json"):
        body=json.dumps(value,ensure_ascii=False).encode() if mime=="application/json" else value
        self.send_response(code); self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Content-Length",str(len(body))); self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        self.send_header("X-Content-Type-Options","nosniff")
        self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if not self.allowed(): return self.respond(403,{"error":"Local requests only."})
        if self.path=="/health": return self.respond(200,{"model":self.server.service.model,"local_only":True})
        paths={"/":("index.html","text/html"),"/ui.js":("ui.js","application/javascript"),"/style.css":("style.css","text/css")}
        if self.path not in paths: return self.respond(404,{"error":"Not found."})
        file,mime=paths[self.path]; self.respond(200,(ROOT/file).read_bytes(),mime)
    def do_POST(self):
        if not self.allowed() or self.headers.get("Origin") not in (None,"http://"+self.headers.get("Host","")):
            return self.respond(403,{"error":"Local requests only."})
        if self.path not in ACTIONS:
            return self.respond(404,{"error":"Not found."})
        self.connection.settimeout(12)
        try:
            n=int(self.headers.get("Content-Length","0"))
            cap=8192
            if n<1 or n>cap or self.headers.get_content_type()!="application/json":
                return self.respond(400,{"error":"Invalid request size or type."})
            data=json.loads(self.rfile.read(n))
            if not isinstance(data,dict): raise ValueError
        except (OSError,TypeError,ValueError):
            return self.respond(400,{"error":"Invalid request."})
        self.connection.settimeout(None)
        try:
            if self.path=="/api/lesson-one/replay":
                if data: return self.respond(400,{"error":"This replay only accepts the built-in Lesson 1 case."})
                from .lesson_one import replay_deadline
                return self.respond(200,replay_deadline())
            self.respond(200,self.server.service.handle(self.path,data))
        except c.LabError as e: self.respond(422,{"error":str(e)})
        except ValueError:
            self.respond(422,{"error":"Invalid calendar action."})
        except (OSError,TypeError):
            self.respond(500,{"error":"The local app could not complete this request."})

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model",choices=c.MODELS,default=c.MODELS[0])
    p.add_argument("--port",type=int,default=8791)
    p.add_argument("--data-dir",type=Path,default=Path.home()/".trust-calendar-course")
    p.add_argument("--open-browser",action="store_true",help="Open the local calendar in your default browser")
    args=p.parse_args()
    os.umask(0o077)
    args.data_dir.mkdir(parents=True,exist_ok=True,mode=0o700)
    with ThreadingHTTPServer(("127.0.0.1",args.port),Handler) as server:
        server.service=Service(args.data_dir/"course-calendar.sqlite3",args.model)
        url=f"http://127.0.0.1:{server.server_port}/"
        print(f"Trust Calendar · {url} · {args.model}",flush=True)
        if args.open_browser:
            threading.Thread(target=webbrowser.open,args=(url,),daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

if __name__=="__main__": main()
