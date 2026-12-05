"""Exercise long histories at 1x/10x using the production stream update API."""
import json
import platform
import statistics
import time
from .stream import ScopedStream
from .replay import event

def measure(n, layout):
    data = [event("attempt", i, id=str(i), call=str(i) if layout=="independent" else "long",
                  amount=100, currency="INR") for i in range(n)]
    if layout=="late":
        for i in range(10, n, 10):
            data[i], data[i-1] = data[i-1], data[i]
    trials = []
    for _ in range(5):
        stream = ScopedStream()
        start = time.perf_counter_ns()
        for e in data:
            stream.update(e)
        trials.append(round((time.perf_counter_ns()-start)/1e6,3))
    return dict(events=n,layout=layout,trials_ms=trials,median_ms=statistics.median(trials))

if __name__=="__main__":
    print(json.dumps(dict(python=platform.python_version(),platform=platform.platform(),
        results=[measure(n,layout) for layout in ("long","independent","late") for n in (100,1000)]),indent=2))
