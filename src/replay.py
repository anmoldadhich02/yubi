import json
from .core import Auditor, Boundary, key, ordered

WORDS="Haan… nahi, ruko, five hundred bola tha."

def event(kind,t,**fields):
    return dict(dict(v=1,id=kind,kind=kind,at=t,seen=t,call="c1",account="a1",action="order1",policy="payment"),**fields)

def simulate(protected=True,arrival=75,commit=100,words=WORDS,policy="payment",case="interrupt"):
    money=dict(amount=500000,currency="INR") if policy=="payment" else {}
    def ev(k,t,**kw):
        return event(k,t,policy=policy,**kw)
    request=ev("attempt",30,**money)
    events=[ev("approve",10,**money) if policy=="payment" else ev("opt_in",10),request,dict(request,id="retry",at=35,seen=35)]
    if case!="clean":
        if policy=="payment":
            events.extend([ev("speech",50,seen=arrival),ev("transcript",55,seen=arrival+5,text=words)])
        else:
            events.append(ev("opt_out",50,seen=arrival))
    if policy=="payment" and case!="clean":
        events.append(ev("cancel_claim",max(commit+10,70)))
    ledger=Boundary()
    available=[]
    for e in ordered(events,"seen"):
        if e["seen"]<=commit and e["kind"]!="cancel_claim":
            ledger.observe(e)
            available.append(e["id"])
    outcome=ledger.decide(request,commit,protected)
    retry=ledger.decide(events[2],commit+1,protected)
    events.extend(e for e in (outcome,retry) if e)
    if case=="missing":
        events=[e for e in events if e["kind"] not in ("settled","blocked","dispatched")]
    return dict(events=ordered(events,"seen"),available=available,effects=len(ledger.effects),findings=audit(events))

def audit(events):
    auditor=Auditor()
    for e in events: auditor.ingest(e)
    return auditor.findings()

def reduce_trace(events,code,status):
    """Keep witnesses and an action attempt for every retained tool outcome."""
    def valid(trace):
        for e in trace:
            if e["kind"] in ("settled","blocked","dispatched"):
                if not any(x["kind"]=="attempt" and key(x)==key(e) and x["policy"]==e["policy"] and x["at"]<=e["at"] for x in trace): return False
        return any(f["code"]==code and f["status"]==status for f in audit(trace))
    if not valid(events): raise ValueError("finding absent or invalid trace")
    for e in events[:]:
        trial=[x for x in events if x!=e]
        if valid(trial): events=trial
    return events

def read_trace(path):
    with open(path) as f: return [json.loads(line) for line in f if line.strip()]
