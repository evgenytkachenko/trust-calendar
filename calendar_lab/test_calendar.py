import sqlite3, tempfile, unittest
from pathlib import Path
from datetime import date,datetime,timedelta
from . import core as c
from .app import Service

TZ=c.zone("America/New_York")

class SchedulerTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db=Path(tmp.name)/"local.sqlite3"
        self.today=datetime.now(c.UTC).astimezone(TZ).date()
        self.d=self.today+timedelta(days=2)
        self.info={"tz":TZ.key,"date":str(self.d)}
    def stamp(self,n):
        return c.local_stamp(self.d,n,TZ)
    def runner(self,**changes):
        def run(*_):
            interpretation=dict(intent="find",date=str(self.d),duration=45,not_before="15:00",
                                finish_by=None,buffer=0,after_last=False)
            interpretation.update(changes)
            return interpretation,{"stage":"test double"}
        return run
    def service(self,**changes):
        return Service(self.db,c.MODELS[0],interpreter=self.runner(**changes))
    def add(self,svc,a="15:00",b="15:30"):
        return svc.handle("/api/block",{**self.info,"start":a,"end":b})
    def week(self,svc):
        return svc.handle("/api/week",self.info)
    def propose(self,svc,text="Find a block."):
        return svc.handle("/api/propose",{"tz":TZ.key,"request":text})
    def test_starts_empty(self):
        self.assertEqual(self.week(self.service()),{"busy":[],"local_only":True})
    def test_manual_busy_block_persists(self):
        self.add(self.service())
        self.assertEqual(self.week(self.service())["busy"],
                         [{"id":1,"start":c.iso(self.stamp(900)),"end":c.iso(self.stamp(930)),"source":"manual"}])
    def test_legacy_import_rows_cannot_be_used(self):
        svc=self.service()
        with sqlite3.connect(self.db) as conn:
            conn.execute("insert into blocks(start,end,source,title) values(?,?,?,?)",
                         (c.iso(self.stamp(900)),c.iso(self.stamp(960)),"snapshot","private data"))
        self.assertEqual(self.week(svc)["busy"],[])
        self.assertEqual(self.propose(svc)["options"][0]["start"],c.iso(self.stamp(900)))
        self.add(svc)
    def test_no_provider_import_or_export_action(self):
        svc=self.service()
        for path in ("connect","disconnect","import","export","clear"):
            with self.subTest(path=path),self.assertRaises(c.LabError):
                svc.handle(f"/api/{path}",self.info)
    def test_manual_overlap_is_blocked(self):
        svc=self.service()
        self.add(svc)
        with self.assertRaisesRegex(c.LabError,"no longer free"): self.add(svc,"15:15","15:45")
    def test_manual_invalid_times(self):
        svc=self.service()
        for a,b in (("15:30","15:30"),("25:00","23:00"),("15:00",None)):
            with self.subTest(a=a,b=b),self.assertRaises(c.LabError): self.add(svc,a,b)
    def test_propose_is_not_a_write_and_confirmation_only_once(self):
        svc=self.service(buffer=15)
        self.add(svc)
        option=self.propose(svc)["options"][0]
        self.assertEqual(option["start"],c.iso(self.stamp(945)))
        self.assertEqual(len(self.week(svc)["busy"]),1)
        recording=svc.handle("/api/confirm",{"token":option["token"],"title":"Focus time"})
        self.assertEqual(recording["saved_to"],"local only")
        self.assertEqual(len(self.week(svc)["busy"]),2)
        with self.assertRaises(c.LabError):svc.handle("/api/confirm",{"token":option["token"]})
    def test_confirmation_rechecks_database(self):
        svc=self.service()
        option=self.propose(svc)["options"][0]
        c.save_block(self.db,self.stamp(900),self.stamp(935),"Busy",source="manual")
        with self.assertRaisesRegex(c.LabError,"Availability changed"):
            svc.handle("/api/confirm",{"token":option["token"]})
    def test_finish_by_is_not_start_after(self):
        svc=self.service()
        response=self.propose(svc,"Find 45 minutes by 3.")
        self.assertEqual(response["interpretation"]["not_before"],"15:00")
        self.assertIsNone(response["validated"]["not_before"])
        self.assertEqual(response["validated"]["finish_by"],"15:00")
        self.assertTrue(response["options"])
        self.assertTrue(all(c.parse_stamp(x["end"])<=self.stamp(900) for x in response["options"]))
    def test_only_text_and_date_go_to_model(self):
        calls=[]
        def runner(*args):
            calls.append(args)
            return self.runner()(*args)
        svc=Service(self.db,c.MODELS[0],interpreter=runner)
        self.add(svc)
        self.propose(svc)
        self.assertEqual(calls,[(c.MODELS[0],"Find a block.",self.today)])
    def test_rejects_unsupported_and_invalid_proposals(self):
        for changes in ({"intent":"unsupported"},{"duration":0},{"not_before":"25:00"}):
            svc=self.service(**changes)
            self.assertFalse(self.propose(svc)["options"])
    def test_remove_only_one_and_requires_confirmation(self):
        svc=self.service()
        self.add(svc)
        self.add(svc,"16:00","16:30")
        first,second=self.week(svc)["busy"]
        with self.assertRaisesRegex(c.LabError,"Confirm"):
            svc.handle("/api/remove-block",first)
        self.assertEqual(len(self.week(svc)["busy"]),2)
        with self.assertRaisesRegex(c.LabError,"no longer"):
            svc.handle("/api/remove-block",{**first,"end":second["end"],"confirmed":True})
        self.assertEqual(svc.handle("/api/remove-block",{**first,"confirmed":True})["removed"],1)
        self.assertEqual(self.week(svc)["busy"],[second])

    def test_reset_clears_all_weeks_and_invalidates_proposals(self):
        svc=self.service()
        self.add(svc)
        choice=self.propose(svc)["options"][0]
        another=self.d+timedelta(days=8)
        svc.handle("/api/block",{"tz":TZ.key,"date":str(another),"start":"15:00","end":"15:30"})
        choice=self.propose(svc)["options"][0]
        with self.assertRaisesRegex(c.LabError,"Confirm"):
            svc.handle("/api/reset",{"confirmed":False})
        self.assertEqual(svc.handle("/api/reset",{"confirmed":True})["removed"],2)
        self.assertEqual(self.week(svc)["busy"],[])
        self.assertEqual(svc.handle("/api/week",{"tz":TZ.key,"date":str(another)})["busy"],[])
        with self.assertRaises(c.LabError):
            svc.handle("/api/confirm",{"token":choice["token"]})

    def test_removes_confirmed_hold_and_reset_does_not_touch_legacy_rows(self):
        svc=self.service()
        choice=self.propose(svc)["options"][0]
        svc.handle("/api/confirm",{"token":choice["token"]})
        hold=self.week(svc)["busy"][0]
        self.assertEqual(hold["source"],"local")
        self.assertEqual(svc.handle("/api/remove-block",{**hold,"confirmed":True})["removed"],1)
        with sqlite3.connect(self.db) as conn:
            conn.execute("insert into blocks(start,end,source,title) values(?,?,?,?)",
                         (c.iso(self.stamp(900)),c.iso(self.stamp(960)),"snapshot","legacy"))
        self.assertEqual(svc.handle("/api/reset",{"confirmed":True})["removed"],0)
        with sqlite3.connect(self.db) as conn:
            self.assertEqual(conn.execute("select count(*) from blocks").fetchone()[0],1)

    def test_clock_gap_and_fold(self):
        with self.assertRaises(c.LabError): c.local_stamp(date(2026,3,8),150,TZ)
        with self.assertRaises(c.LabError): c.local_stamp(date(2026,11,1),90,TZ)

if __name__=="__main__": unittest.main()
