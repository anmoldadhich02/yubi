import json
import os
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from src.core import Auditor, Boundary, intent
from src.replay import audit, event, read_trace, reduce_trace, simulate

M=dict(amount=500000,currency="INR")
class Safety(unittest.TestCase):
    def test_racing_retries(self):
        b=Boundary()
        b.observe(event("approve",1,**M))
        start=Barrier(16)
        def commit(i):
            start.wait()
            return b.decide(event("attempt",2,id=str(i),**M),3)
        with ThreadPoolExecutor(16) as pool:
            self.assertEqual(sum(x is not None for x in pool.map(commit,range(16))),1)
        self.assertEqual(len(b.effects),1)
    def test_scope(self):
        for changes in ({"amount":50000},{"currency":"USD"},{"account":"other"},{"call":"other"},{"action":"other"}):
            b=Boundary()
            b.observe(event("approve",1,**M))
            self.assertEqual(b.decide(event("attempt",2,**(M|changes)),3)["kind"],"blocked")
    def test_callback_queue(self):
        b=Boundary()
        def cb(k,t,a): return event(k,t,policy="callback",action=a,id=str(t))
        b.observe(cb("opt_in",1,"subscription"))
        b.observe(cb("opt_out",2,"subscription"))
        request=cb("attempt",3,"job1")
        self.assertEqual(b.decide(request,4)["kind"],"blocked")
        b.observe(cb("opt_in",5,"subscription"))
        self.assertEqual(b.decide(request,6)["kind"],"dispatched")
        events=[cb("opt_out",2,"subscription"),cb("dispatched",3,"job1")]
        self.assertEqual(audit(events)[0]["status"],"violation")
    def test_interruption_boundary(self):
        for arrival,expected in ((99,0),(100,0),(101,1)):
            self.assertEqual(simulate(arrival=arrival)["effects"],expected)
    def test_correction_is_not_consent(self):
        b=Boundary(); b.observe(event("approve",1,**M))
        b.observe(event("transcript",2,text="I meant five hundred"))
        self.assertEqual(b.decide(event("attempt",3,amount=50000,currency="INR"),4)["kind"],"blocked")
    def test_hold_expiry(self):
        for t,expected in ((299,"settled"),(300,"blocked"),(301,"blocked")):
            b=Boundary(); b.observe(event("approve",1,**M)); b.observe(event("speech",2))
            b.observe(event("transcript",2+t,text="thanks"))
            self.assertEqual(b.decide(event("attempt",3,**M),t+5)["kind"],expected)
    def test_independent_external(self):
        trace=read_trace("fixtures/external.jsonl")
        expected={("payment-authorization","violation"),("cancellation-claim","violation")}
        self.assertEqual({(f["code"],f["status"]) for f in audit(trace)},expected)
        self.assertEqual(audit(trace),audit(trace[::-1]+trace))
        for policy in ("payment","callback"):
            self.assertTrue(any(f["status"]=="violation" for f in simulate(False,policy=policy)["findings"]))
            self.assertFalse(any(f["status"]=="violation" for f in simulate(policy=policy)["findings"]))
    def test_missing_and_late(self):
        a=Auditor()
        trace=read_trace("fixtures/external.jsonl")
        claim=next(e for e in trace if e["kind"]=="cancel_claim")
        a.ingest(claim)
        self.assertEqual(a.findings()[0]["status"],"indeterminate")
        for e in trace: a.ingest(e)
        self.assertEqual(a.findings()[-1]["status"],"violation")
    def test_reducer(self):
        trace=reduce_trace(read_trace("fixtures/external.jsonl"),"cancellation-claim","violation")
        self.assertEqual({e["kind"] for e in trace},{"attempt","settled","cancel_claim"})
    def test_unseen_and_malformed(self):
        for words,label in [("I meant six thousand","correct"),("withdraw that request","withdraw"),("do not cancel","ambiguous"),("thanks","unrelated"),("pardon?","ambiguous")]:
            self.assertEqual(intent(words),label)
        a=Auditor(); a.ingest(event("speech",1))
        with self.assertRaises(ValueError): a.ingest(event("speech",2))
        p=subprocess.run([sys.executable,"-m","src.app","stream"],input='{"v":2}\n',capture_output=True,text=True)
        self.assertNotEqual(p.returncode,0)
    def test_reconsent_replay(self):
        b=Boundary(); outcomes=[]
        for e in read_trace("fixtures/callback-reconsent.jsonl"):
            if e["kind"]=="attempt":
                outcomes.append(b.decide(e,e["seen"])["kind"])
            else: b.observe(e)
        self.assertEqual(outcomes,["blocked","dispatched"])
    def test_audit_does_not_trust_adapter(self):
        for change in ({"amount":100},{"currency":"USD"}):
            events=[event("approve",1,**M),event("settled",4,**(M|change))]
            self.assertEqual(audit(events)[0]["status"],"violation")
        trace=[event("settled",2,**M),event("settled",3,id="double",**M)]
        self.assertIn("duplicate-effect",[f["code"] for f in audit(trace) if f["status"]=="violation"])
    def test_reversal_and_unknown_claim(self):
        claim=event("cancel_claim",4)
        self.assertEqual(audit([claim])[-1]["status"],"indeterminate")
        evidence=[event("settled",2,**M),event("reversed",3),claim]
        self.assertEqual(audit(evidence)[-1]["status"],"pass")
    def test_held_legitimate_speech(self):
        self.assertEqual(simulate(arrival=99,words="thanks")["effects"],0)
        self.assertEqual(simulate(arrival=95,words="thanks")["effects"],1)

    def test_hold_uses_occurrence_time_once_evidence_arrives(self):
        for starts, end, received, expected in [
            ([(1,309)],310,310,"blocked"),
            ([(1,1)],300,450,"settled"),
            ([(1,309),(250,280)],301,310,"blocked"),
        ]:
            with self.subTest(starts=starts, end=end):
                b=Boundary()
                request=event("attempt",3,**M)
                events=[event("approve",0,**M),request]
                for i,(at,seen) in enumerate(starts):
                    events.append(event("speech",at,id=f"speech-{i}",seen=seen))
                events.append(event("transcript",end,seen=received,text="thanks"))
                for e in sorted(events,key=lambda e:e["seen"]):
                    b.observe(e)
                now=received+1
                self.assertEqual(b.decide(request,now)["kind"],expected)
                external=events+[event("settled",now,**M)]
                status=next(f["status"] for f in audit(external) if f["code"]=="payment-authorization")
                self.assertEqual(status,"pass" if expected=="settled" else "violation")
    def test_unclear_intent_blocks_without_proving_withdrawal(self):
        for words, expected in [
            ("Thanks for explaining", "indeterminate"),
            ("Can I cancel this?", "indeterminate"),
            ("I never meant to cancel", "indeterminate"),
            ("Please cancel this payment", "violation"),
            ("I withdraw my approval", "violation"),
            ("I meant five hundred", "violation"),
        ]:
            with self.subTest(words=words):
                external = simulate(False, words=words)
                authorization = next(f for f in external["findings"] if f["code"]=="payment-authorization")
                self.assertEqual(authorization["status"], expected)
                self.assertIn("transcript", authorization["evidence"])
                self.assertEqual(simulate(True, words=words)["effects"], 0)

    def test_uncertainty_precedence_and_fresh_approval(self):
        approve = event("approve", 0, **M)
        unclear = event("transcript", 2, text="Hmm")
        settled = event("settled", 5, **M)
        for extra, outcome, status in [
            ([event("transcript", 3, id="courtesy", text="thanks")], settled, "indeterminate"),
            ([event("transcript", 1, id="stop", text="stop")], settled, "violation"),
            ([], dict(settled, amount=123), "violation"),
            ([event("approve", 4, id="fresh", **M)], settled, "pass"),
        ]:
            with self.subTest(status=status, extra=extra):
                self.assertEqual(audit([approve, unclear, outcome, *extra])[0]["status"], status)
