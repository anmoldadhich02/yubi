import json
import subprocess
import sys
import unittest
from src.core import intent
from src.replay import audit, event, simulate
from src.stream import ScopedStream

class StreamTests(unittest.TestCase):
    def test_scoped_replacements_equal_batch_after_each_input(self):
        traces=[]
        for call,policy in (("a","payment"),("b","callback"),("a","callback")):
            traces.extend(dict(e,call=call,id=call+policy+e["id"]) for e in simulate(False,policy=policy)["events"])
        events = traces[::2]+traces[1::2]+traces[:1]
        data="".join(json.dumps(e)+"\n" for e in events)
        output=subprocess.check_output([sys.executable,"-m","src.app","stream","--updates"],input=data,text=True)
        views={}
        for i,line in enumerate(output.splitlines()):
            update=json.loads(line)
            views[(update["call"],update["account"])]=update["findings"]
            merged=[json.dumps(f,sort_keys=True) for group in views.values() for f in group]
            self.assertCountEqual(merged,[json.dumps(f,sort_keys=True) for f in audit(events[:i+1])])
        self.assertEqual(len(output.splitlines()),len(events))

    def test_conflicting_global_id(self):
        stream=ScopedStream()
        e=event("speech",7)
        stream.update(e)
        with self.assertRaises(ValueError): stream.update(dict(e,account="other"))

    def test_correction_requires_amount(self):
        for words in ("I meant what I said, go ahead with the payment.","Send a receipt instead","I meant five minutes later","Meet at five instead"):
            self.assertEqual(intent(words),"ambiguous")
            findings=simulate(False,words=words)["findings"]
            self.assertEqual(next(f["status"] for f in findings if f["code"]=="payment-authorization"),"indeterminate")
        for words in ("Change the amount to 735 rupees","I meant eighty five","Haan, nahi, ruko, five hundred bola tha"):
            self.assertEqual(intent(words),"correct")

    def test_withdrawal_targets_action_or_consent(self):
        for text in ("Stop explaining and go ahead with the payment.", "Cancel the reminder",
                     "Withdraw the complaint", "Stop sending me receipts"):
            self.assertEqual(intent(text), "ambiguous")
            verdict = simulate(False, words=text)["findings"][0]
            self.assertEqual(verdict["status"], "indeterminate")
        for text in ("Cancel the transfer immediately", "Please stop my debit", "I revoke my consent"):
            self.assertEqual(intent(text), "withdraw")

    def test_partial_replays_match_batch_across_arrival_orders(self):
        import random
        for seed in range(40):
            rng = random.Random(seed)
            events = []
            for policy in ("payment", "callback"):
                for idx in range(3):
                    trace = simulate(False, policy=policy)["events"]
                    events.extend(dict(e, id=f"{idx}-{policy}-{e['id']}", action=str(idx)) for e in trace)
            events += rng.sample(events, 5)
            rng.shuffle(events)
            scope = ScopedStream()
            for i, e in enumerate(events):
                self.assertEqual(scope.update(e)["findings"], audit(events[:i+1]), (seed, i))

    def test_ordered_events_advance_once_and_snapshots_are_detached(self):
        from unittest.mock import patch
        from src.core import AuditState
        stream = ScopedStream()
        original = AuditState.apply
        with patch.object(AuditState, "apply", autospec=True, side_effect=original) as apply:
            for i in range(1000):
                last = event("attempt", i, id=str(i), amount=1, currency="INR")
                stream.update(last)
            stream.update(last)
            self.assertEqual(apply.call_count, 1000)
        settled = event("settled", 1001, amount=1, currency="INR")
        view = stream.update(settled)
        view["findings"][0]["evidence"].clear()
        self.assertEqual(stream.update(settled)["findings"][0]["evidence"], ["settled"])
