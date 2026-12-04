"""Paced bursts with an independent producer and a bounded-duration load."""
from concurrent.futures import ThreadPoolExecutor
import json
import statistics
import time
from .bench import percentile
from .replay import simulate

def run(rate,bursts=40,batch=16):
    latency=[]
    def evaluate(deadline,i):
        simulate(arrival=50+(i%101),policy=("callback" if i%2 else "payment"))
        return (time.perf_counter()-deadline)*1000
    with ThreadPoolExecutor(4) as pool:
        start=time.perf_counter()
        futures=[]
        for b in range(bursts):
            deadline=start+b*batch/rate
            time.sleep(max(deadline-time.perf_counter(),0))
            futures.extend(pool.submit(evaluate,deadline,b*batch+j) for j in range(batch))
        latency=[f.result() for f in futures]
    return dict(offered_calls_s=rate,actual_calls_s=round(len(latency)/(time.perf_counter()-start)),calls=len(latency),workers=4,burst=batch,p95_due_to_finish_ms=round(percentile(latency,.95),2),max_ms=round(max(latency),2))

if __name__=="__main__":
    for _ in range(100): simulate()
    print(json.dumps([run(r) for r in (1000,10000)],indent=2))
