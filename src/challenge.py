"""Exhaustive integer-clock assignments for a single disputed ledger action."""
from itertools import product
from .core import Boundary, check, key, ordered
from .replay import audit, event

MONEY = {"amount": 500000, "currency": "INR"}

def examine(events, windows, precedes, claim_id, complete_ledger, limit=4096):
    """Complete ledger means reversals through claim time are independently attested."""
    if not 1 <= len(events) <= 12 or not 1 <= limit <= 4096:
        raise ValueError("unsupported search size")
    by_id = {}
    for e in events:
        check(e)
        if e["id"] in by_id:
            raise ValueError("expected distinct evidence IDs")
        by_id[e["id"]] = e
    if claim_id not in by_id or type(complete_ledger) is not bool:
        raise ValueError("invalid claim ID or coverage attestation")
    if sum(e["kind"]=="settled" for e in events)>1:
        raise ValueError("proof search supports one settlement")
    if any(a not in by_id or b not in by_id for a,b in precedes):
        raise ValueError("unknown causal endpoint")
    claim = by_id[claim_id]
    if claim["kind"] != "cancel_claim" or any(key(e) != key(claim) or e["policy"] != "payment" for e in events):
        raise ValueError("expected one payment scope and a cancellation claim")
    axes = []
    for eid, (lo, hi) in windows.items():
        if eid not in by_id or type(lo) is not int or type(hi) is not int or not 0 <= lo <= hi <= by_id[eid]["seen"]:
            raise ValueError("inconsistent clock window")
        axes.append(range(lo, hi + 1))
    witnesses = {}
    feasible = 0
    for count, values in enumerate(product(*axes)):
        if count == limit:
            return dict(complete=False, histories=feasible, verdicts={}, witnesses=list(witnesses.values()))
        times = dict(zip(windows, values))
        trace = [dict(e, at=times.get(e["id"], e["at"])) for e in events]
        clock = {e["id"]:e["at"] for e in trace}
        if any(clock[first] >= clock[second] for first, second in precedes):
            continue
        feasible += 1
        findings = audit(trace)
        auth = next((f["status"] for f in findings if f["code"]=="payment-authorization"), "indeterminate")
        cancellation = next(f["status"] for f in findings if f["code"]=="cancellation-claim" and f["evidence"][-1]==claim_id)
        if cancellation=="violation" and not complete_ledger:
            cancellation="indeterminate"
        settled=any(e["kind"]=="settled" and e["at"]<=clock[claim_id] for e in trace)
        result=(auth,cancellation,"confirmed" if settled else "indeterminate")
        if result not in witnesses:
            witnesses[result]=dict(authorization=auth,cancellation=cancellation,
                timeline=[dict(id=e["id"],at=e["at"]) for e in ordered(trace,"at")])
    if not feasible:
        raise ValueError("no clock assignment satisfies the evidence")
    verdicts={}
    for i,k in enumerate(("authorization","cancellation","debit")):
        statuses={outcomes[i] for outcomes in witnesses}
        verdicts[k]=statuses.pop() if len(statuses)==1 else "indeterminate"
    return dict(complete=True,histories=feasible,verdicts=verdicts,witnesses=list(witnesses.values()))

def challenge(radius=2,receipt=True,coverage=True):
    if type(radius) is not int or not 0<=radius<=10 or any(type(x) is not bool for x in (receipt,coverage)):
        raise ValueError("invalid evidence controls")
    events=[event("approve",10,**MONEY),event("attempt",30,**MONEY),
            event("transcript",99,seen=120,text="I meant five hundred"),event("cancel_claim",130)]
    edges=[("approve","attempt"),("transcript","cancel_claim")]
    if receipt:
        events.append(event("settled",100,**MONEY))
        edges.extend([("attempt","settled"),("settled","cancel_claim")])
    return examine(events,{"transcript":(99-radius,99+radius)},edges,"cancel_claim",coverage)

def experiment(wait):
    if type(wait) is not int or not 0<=wait<=100:
        raise ValueError("hold must be 0 to 100 ms")
    cases=[("courtesy","thanks",10),("courtesy","thank you",40),("courtesy","thanks",80),
           ("correction","I meant five hundred",30),("withdrawal","stop",60),
           ("ambiguous","hmm",20),("unresolved",None,None),("late withdrawal","stop",40)]
    rows=[]
    for label,words,delay in cases:
        ledger=Boundary()
        req=event("attempt",30,**MONEY)
        ledger.observe(event("approve",10,**MONEY))
        speech=event("speech",80,seen=110 if label=="late withdrawal" else 95)
        inputs=[speech]
        if words is not None:
            inputs.append(event("transcript",85,seen=100+delay,text=words))
        outcome=None
        for now in sorted({100,100+wait,*(e["seen"] for e in inputs if e["seen"]>=100)}):
            for e in inputs:
                if e["seen"]<=now: ledger.observe(e)
            outcome=ledger.decide(req,now,max_wait=wait)
            if outcome: break
        rows.append(dict(case=label,legitimate=label=="courtesy",outcome=outcome["kind"],delay=now-100))
    completed=[r["delay"] for r in rows if r["legitimate"] and r["outcome"]=="settled"]
    return dict(rows=rows,unsafe=sum(not r["legitimate"] and r["outcome"]=="settled" for r in rows),
        blocked=sum(r["legitimate"] and r["outcome"]=="blocked" for r in rows),
        mean_wait=round(sum(completed)/len(completed),1) if completed else None)
