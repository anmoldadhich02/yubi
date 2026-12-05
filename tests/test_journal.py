import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from src.journal import JournalStream
from src.replay import event

class JournalTests(unittest.TestCase):
    def test_restart_after_output_loss_with_late_evidence(self):
        money=dict(amount=73500,currency="INR")
        approved=event("approve",0,**money)
        paid=event("settled",5,**money)
        stop=event("transcript",3,seen=8,text="stop the payment")
        with tempfile.TemporaryDirectory() as tmp:
            cmd=[sys.executable,"-m","src.app","stream","--updates","--journal",str(Path(tmp)/"audit.db")]
            def run(events):
                data="".join(json.dumps(e)+"\n" for e in events)
                text=subprocess.check_output(cmd,input=data,text=True)
                return json.loads(text.splitlines()[-1])["findings"]
            self.assertEqual(run([approved,paid])[0]["status"],"pass")
            run([stop])  # Consumer discards response and retries after restart.
            result=run([stop])
            self.assertEqual(len(result),1)
            self.assertEqual(result[0]["status"],"violation")

    def test_multiple_handles_and_conflict_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"audit.db"
            with closing(JournalStream(path)) as a, closing(JournalStream(path)) as b:
                m=dict(amount=100,currency="INR")
                a.update(event("approve",0,**m))
                self.assertEqual(b.update(event("settled",2,**m))["findings"][0]["status"],"pass")
                with self.assertRaises(ValueError):
                    b.update(event("approve",0,amount=5,currency="INR"))
                self.assertEqual(a.update(event("transcript",1,seen=3,text="cancel"))["findings"][0]["status"],"violation")
