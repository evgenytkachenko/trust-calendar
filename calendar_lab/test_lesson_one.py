import unittest
from datetime import date
from . import core
from .lesson_one import CASES, grade, raw_failure_reason, replay_deadline

class LessonOneGradeTest(unittest.TestCase):
    tz=core.zone("America/New_York")
    target=date(2026,12,3)
    def response(self,case,a,b,**changes):
        actual=dict(intent="find",date=str(self.target),duration=45,not_before=case["not_before"],
                    finish_by=case["finish_by"],buffer=0,after_last=False)
        actual.update(changes)
        return {"interpretation":actual,"options":[{"start":core.iso(core.local_stamp(self.target,a,self.tz)),
                                                    "end":core.iso(core.local_stamp(self.target,b,self.tz))}]}
    def test_guarded_output_can_pass_while_model_fails(self):
        a,b=CASES
        out=grade(b,self.response(b,540,585,not_before="15:00",finish_by=None),self.target,self.tz)
        self.assertEqual((out["shape"],out["raw_meaning"],out["final_slots"]),("PASS","FAIL","PASS"))
        self.assertEqual(grade(a,self.response(a,900,945),self.target,self.tz)["final_slots"],"PASS")
    def test_independent_eval_catches_wrong_and_empty_outcome(self):
        b=CASES[1]
        for start,end in ((870,915),(960,1005),(600,630)):
            with self.subTest(start=start,end=end):
                self.assertEqual(grade(b,self.response(b,start,end),self.target,self.tz)["final_slots"],"FAIL")
        self.assertEqual(grade(b,{"interpretation":None,"options":[]},self.target,self.tz)["final_slots"],"FAIL")
    def test_replay_keeps_captured_error_and_rechecks_read_only(self):
        from unittest.mock import patch
        with patch.object(core,"model_parse",side_effect=AssertionError("Replay must not call Ollama")):
            first=replay_deadline()
            second=replay_deadline()
        self.assertEqual(first["mode"],"saved_reply_replay")
        self.assertEqual(first["interpretation"]["not_before"],"15:00")
        self.assertIsNone(first["interpretation"]["finish_by"])
        self.assertIsNone(first["validated"]["not_before"])
        self.assertEqual(first["validated"]["finish_by"],"15:00")
        self.assertEqual(first["scores"]["raw_meaning"],"FAIL")
        self.assertEqual(first["scores"]["final_slots"],"PASS")
        self.assertEqual(first["options"],second["options"])
        self.assertTrue(all(set(option)=={"start","end"} for option in first["options"]))
        from datetime import datetime
        self.assertEqual(datetime.fromisoformat(first["options"][0]["start"]).astimezone(self.tz).strftime("%H:%M"),"09:00")
    def test_last_meeting_condition_would_skip_valid_early_slot(self):
        from datetime import datetime
        synthetic_busy = [{
            "start": core.iso(core.local_stamp(self.target,960,self.tz)),
            "end": core.iso(core.local_stamp(self.target,1020,self.tz)),
        }]
        def start(after_last):
            options=core.slots(self.target,self.tz,900,1080,45,0,after_last,synthetic_busy,
                               datetime(2026,12,2,tzinfo=core.UTC))
            return options[0][0].astimezone(self.tz).strftime("%H:%M")
        self.assertEqual(start(False),"15:00")
        self.assertEqual(start(True),"17:00")
        a=CASES[0]
        self.assertEqual(grade(a,self.response(a,960,1005),self.target,self.tz)["final_slots"],"FAIL")

    def test_raw_failure_reasons_match_observed_fields(self):
        a,b=CASES
        def reason(case, result):
            return raw_failure_reason({"case":case, "raw":result["interpretation"],
                                       "scores":grade(case,result,self.target,self.tz)})
        extra=reason(a,self.response(a,900,945,after_last=True))
        self.assertIn("Added",extra)
        self.assertNotIn("deadline",extra)
        deadline=reason(b,self.response(b,540,585,not_before="15:00",finish_by=None,after_last=True))
        self.assertIn("Used 15:00 as a start time",deadline)
        self.assertIn("Added",deadline)
        self.assertEqual(reason(a,self.response(a,900,945)),"")
        self.assertIn("expected format",reason(a,{"interpretation":None,"options":[]}))
        self.assertEqual(reason(a,self.response(a,900,945,duration=30)),"Mismatched fields: duration.")

    def test_checks_all_proposals(self):
        b=CASES[1]
        result=self.response(b,540,585)
        result["options"]+=self.response(b,930,975)["options"]
        self.assertEqual(grade(b,result,self.target,self.tz)["final_slots"],"FAIL")
