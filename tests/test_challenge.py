import json
import unittest
from src.challenge import MONEY, challenge, examine, experiment
from src.core import Boundary
from src.export import export
from src.replay import event

class EvidenceChallenge(unittest.TestCase):
    def test_default_histories_contain_opposite_witnesses(self):
        result=challenge()
        self.assertTrue(result["complete"])
        self.assertEqual(result["histories"],5)
        self.assertEqual(result["verdicts"], dict(debit="confirmed", authorization="indeterminate", cancellation="violation"))
        for w in result["witnesses"]:
            t={e["id"]:e["at"] for e in w["timeline"]}
            self.assertEqual(w["authorization"],"violation" if t["transcript"]<=t["settled"] else "pass")
        self.assertEqual({w["authorization"] for w in result["witnesses"]},{"violation","pass"})

    def test_tie_and_missing_sources(self):
        self.assertEqual(challenge(1)["verdicts"]["authorization"],"violation")
        self.assertEqual(challenge(2,False)["verdicts"],dict.fromkeys(("debit","authorization","cancellation"),"indeterminate"))
        self.assertEqual(challenge(0,True,False)["verdicts"],dict(debit="confirmed",authorization="violation",cancellation="indeterminate"))

    def test_search_bound_and_causality(self):
        claim=event("cancel_claim",10)
        settle=event("settled",5,seen=10,**MONEY)
        args=([settle,claim],{"settled":(5,10)},[("settled","cancel_claim")],"cancel_claim",True)
        self.assertFalse(examine(*args,limit=2)["complete"])
        self.assertEqual(examine(*args,limit=2)["verdicts"],{})
        self.assertEqual(examine(*args)["histories"],5)
        with self.assertRaises(ValueError): examine([settle,claim],{},[("cancel_claim","settled")],"cancel_claim",True)

    def test_same_workload_all_holds(self):
        baseline=experiment(0)
        self.assertEqual((baseline["unsafe"],baseline["blocked"],baseline["mean_wait"]),(1,3,None))
        for w in range(101):
            r=experiment(w)
            self.assertEqual(r["unsafe"],1)
            self.assertEqual(r["blocked"],sum(d>w for d in (10,40,80)))
            self.assertEqual([s['case'] for s in r["rows"]],[s['case'] for s in baseline["rows"]])

    def test_retry_cannot_extend_hold(self):
        b=Boundary()
        b.observe(event("approve",1,**MONEY)); b.observe(event("speech",5))
        req=event("attempt",2,**MONEY)
        self.assertIsNone(b.decide(req,10,max_wait=10))
        self.assertIsNone(b.decide(dict(req,id="retry"),19,max_wait=500))
        self.assertEqual(b.decide(req,20,max_wait=500)["kind"],"blocked")
        self.assertFalse(b.effects)

    def test_export_contains_all_live_control_results(self):
        data=json.loads(export().split('id="snapshot">')[1].split('</script>')[0])
        self.assertEqual(len(data["proofs"]),44)
        self.assertEqual(len(data["holds"]),11)
        for k,r in data["proofs"].items():
            radius,receipt,coverage=map(int,k.split(","))
            self.assertEqual(r,challenge(radius,bool(receipt),bool(coverage)))
        for w,r in data["holds"].items(): self.assertEqual(r,experiment(int(w)))
