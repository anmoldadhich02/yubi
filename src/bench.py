"""Paired workload. Independent oracle uses generator facts, never findings."""
import argparse
from collections import Counter
import json
import os
import platform
import random
import resource
import statistics
import sys
import time
from .replay import WORDS, simulate

def percentile(values,p):
    return sorted(values)[int((len(values)-1)*p)]

def trial(n,seed):
    rand=random.Random(seed)
    counts=Counter()
    samples=[]
    events=0
    for _ in range(100): simulate()
    begin=time.perf_counter()
    for i in range(n):
        policy=rand.choice(["payment","callback"])
        case=rand.choice(["clean","interrupt","interrupt","missing"])
        a=rand.randint(50,160); c=rand.randint(60,140)
        for guarded in (False,True):
            start=time.perf_counter_ns()
            r=simulate(guarded,a,c,WORDS,policy,case)
            samples.append((time.perf_counter_ns()-start)/1000)
            events+=len(r["events"])
            effected=case=="clean" or not guarded or a>c
            if effected!=bool(r["effects"]): raise RuntimeError("ledger mismatch")
            expected=set()
            if case=="interrupt" and effected:
                expected.add("payment-authorization" if policy=="payment" else "callback-permission")
                if policy=="payment": expected.add("cancellation-claim")
            actual={f["code"] for f in r["findings"] if f["status"]=="violation"}
            tag=policy+("/protected" if guarded else "/external")
            for label,num in [("detected",len(expected & actual)),("miss",len(expected-actual)),("false_alarm",len(actual-expected)),("indeterminate",sum(f["status"]=="indeterminate" for f in r["findings"])),("legitimate_block",int(case=="clean" and not r["effects"]))]:
                counts[tag+"/"+label]+=num
    elapsed=time.perf_counter()-begin
    return dict(seconds=round(elapsed,3),events=events,events_s=round(events/elapsed),p50_us=round(percentile(samples,.5),1),p95_us=round(percentile(samples,.95),1),p99_us=round(percentile(samples,.99),1),counts=dict(counts))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--calls",type=int,default=100000);p.add_argument("--trials",type=int,default=3);p.add_argument("--seed",type=int,default=23);a=p.parse_args()
    results=[trial(a.calls,a.seed) for _ in range(a.trials)]
    print(json.dumps(dict(calls_per_mode=a.calls,seed=a.seed,python=sys.version.split()[0],machine=platform.platform(),cpu_count=os.cpu_count(),trials=results,peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),indent=2))
    if any(v for r in results for k,v in r['counts'].items() if k.endswith(('/miss','/false_alarm','/legitimate_block'))): sys.exit(1)
