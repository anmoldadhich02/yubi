"""Time the released CLI including startup, JSON parsing, audit and output serialization."""
import argparse
import json
import platform
import random
import subprocess
import sys
import tempfile
import time
from .replay import event

def workload(source, calls, seed):
    rng = random.Random(seed)
    count = 0
    for i in range(calls):
        amount = dict(amount=rng.randint(1,1000000), currency="INR")
        events = [event("approve",1,**amount), event("attempt",2,**amount),event("settled",4,**amount)]
        if rng.randrange(2):
            events.append(event("transcript",3,seen=5,text="Please cancel"))
        if rng.randrange(4)==0:
            events.append(events[1])
        for e in events:
            source.write(json.dumps(dict(e,call=str(i),id=f"{i}-{e['id']}"))+"\n")
            count+=1
    source.flush()
    return count

def measure(calls,seed,updates):
    with tempfile.TemporaryFile(mode="w+") as source:
        events=workload(source,calls,seed)
        source.seek(0)
        command=[sys.executable,"-m","src.app","stream"]
        if updates: command.append("--updates")
        start=time.perf_counter()
        subprocess.run(command,stdin=source,stdout=subprocess.DEVNULL,check=True)
        elapsed=time.perf_counter()-start
    return dict(calls=calls,events=events,seed=seed,updates=updates,seconds=round(elapsed,4),
                events_s=round(events/elapsed))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--calls",type=int,default=100000)
    args=p.parse_args()
    measurements=[]
    for seed in (23,47,71):
        for updates in (False,True):
            measurements.append(measure(250,seed,updates))
        measurements.append(measure(args.calls,seed,True))
    print(json.dumps(dict(python=platform.python_version(),platform=platform.platform(),runs=measurements),indent=2))
