"""CallProof v1. All clocks are integer milliseconds on one trusted clock."""
import re
from threading import Lock

INPUTS = "approve speech transcript opt_out opt_in attempt".split()
OUTCOMES = "settled blocked dispatched reversed".split()
KINDS = INPUTS + OUTCOMES + ["cancel_claim"]
PRIORITY = {k: i for i, k in enumerate(KINDS)}
BASE = ("call", "account", "action")
HOLD_MS = 300

# A correction needs an amount phrase alongside a replacement instruction.
_NUMBER = r"(?:[0-9]+|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|lakh|million)"
_AMOUNT = rf"(?:(?:rs|inr|rupees|a) )?{_NUMBER}(?: (?:and )?{_NUMBER})*(?: rupees)?"
_CORRECTION = re.compile(
    rf"(?:^| )(?:i meant|make it|it should be|change (?:it|the amount) to) {_AMOUNT}$"
    rf"|^(?:please )?(?:use|pay|send|charge) {_AMOUNT} instead$"
    rf"|(?:^| ){_AMOUNT} bola tha$"
)

# A bare interruption can stop an action. A qualified command must target
# the payment or its authorization, not another activity in the conversation.
_WITHDRAWAL = re.compile(
    r"(?:(?:please|wait) )*(?:stop|withdraw|ruko|cancel|i (?:hereby )?(?:withdraw|revoke))"
    r"(?: (?:it|this|that|(?:(?:the|this|that|my) )?"
    r"(?:payment|transfer|transaction|debit|request|instruction|consent|authorization|approval)))?"
    r"(?: (?:now|immediately|please))?"
)

def intent(text):
    words = " ".join(re.findall(r"[^\W_]+", text.lower()))
    # A question, negation or hypothetical mentioning cancellation is weak evidence.
    if ("?" in text or re.search(r"\b(don t|didn t|not|never|if)\b", words)
            or re.match(r"(can i|could i|what|why|how|did|does|would)\b", words)):
        return "ambiguous"
    if _CORRECTION.search(words):
        return "correct"
    if _WITHDRAWAL.fullmatch(words):
        return "withdraw"
    if words in {"thank you", "thanks", "okay thanks"}:
        return "unrelated"
    return "ambiguous"

def key(e):
    return tuple(e[k] for k in BASE)

def terms(e):
    return e.get("amount"), e.get("currency")

def check(e):
    if not isinstance(e, dict) or type(e.get("v")) is not int or e["v"] != 1:
        raise ValueError("expected v=1 event object")
    for k in (*BASE, "id", "kind"):
        if not isinstance(e.get(k), str) or not e[k].strip():
            raise ValueError("missing or invalid " + k)
    if e["kind"] not in KINDS or any(type(e.get(k)) is not int or e[k]<0 for k in ("at","seen")) or e["seen"]<e["at"]:
        raise ValueError("invalid kind or event clocks")
    if e.get("policy") not in ("payment","callback"):
        raise ValueError("invalid policy")
    k = e["kind"]
    if (k in ("approve","settled","reversed","cancel_claim") and e["policy"]!="payment") or (k in ("opt_in","opt_out","dispatched") and e["policy"]!="callback"):
        raise ValueError("event incompatible with policy")
    if e["policy"]=="payment" and k in ("approve","settled","attempt"):
        if type(e.get("amount")) is not int or e["amount"]<=0 or not re.fullmatch("[A-Z]{3}",str(e.get("currency",""))):
            raise ValueError("invalid payment terms")
    if k=="transcript" and not isinstance(e.get("text"),str):
        raise ValueError("missing transcript")

def ordered(events, clock):
    return sorted(events,key=lambda e:(e[clock],e["at"],PRIORITY[e["kind"]],e["id"]))

class Auditor:
    def __init__(self):
        self.events = {}

    def ingest(self,e):
        check(e)
        old = self.events.get(e["id"])
        if old is not None and old != e:
            raise ValueError("conflicting event id")
        self.events[e["id"]] = e.copy()

    def findings(self):
        state = AuditState()
        for e in ordered(self.events.values(), "at"):
            state.apply(e)
        return state.snapshot()


class AuditState:
    """Fold events in canonical order. Batch and streaming share this policy."""
    def __init__(self):
        self.states = {}
        self.resolved = []
        self.callback_permissions = {}

    def apply(self, e):
        s = self.states.setdefault((e["policy"],key(e)),{})
        k = e["kind"]
        def finding(code, status, *evidence):
            self.resolved.append(dict(code=code,status=status,evidence=[x["id"] for x in evidence if x]+[e["id"]]))
        if k=="attempt":
            s["attempt"]=e
        if k=="approve":
            s.update(approval=e, invalid=None, uncertain=None, speech=None)
        elif k=="speech":
            if s.get("speech") is None:
                s["speech"]=e
        elif k=="transcript":
            meaning = intent(e["text"])
            start = s.get("speech")
            expired = start is not None and e["at"] - start["at"] >= HOLD_MS
            if meaning in ("correct", "withdraw") or expired:
                s["invalid"] = e
            elif meaning == "ambiguous":
                s["uncertain"] = e
            s["speech"]=None
        elif k in ("opt_in","opt_out"):
            self.callback_permissions[key(e)[:2]]=e
        elif k=="settled":
            a=s.get("approval")
            if s.get("settled"):
                finding("duplicate-effect","violation",s["settled"])
            if s.get("invalid") or (a and terms(a)!=terms(e)):
                finding("payment-authorization","violation",a,s.get("invalid"))
            elif not a or s.get("speech") or s.get("uncertain"):
                finding("payment-authorization","indeterminate",a,s.get("uncertain"),s.get("speech"))
            else:
                finding("payment-authorization","pass",a)
            s["settled"]=e
        elif k=="dispatched":
            p=self.callback_permissions.get(key(e)[:2])
            finding("callback-permission","indeterminate" if not p else "pass" if p["kind"]=="opt_in" else "violation",p)
            if s.get("dispatch"):
                finding("duplicate-effect","violation",s["dispatch"])
            s["dispatch"]=e
        elif k in ("blocked","reversed"):
            s[k]=e
        elif k=="cancel_claim":
            settled=s.get("settled")
            reversed_after=settled and s.get("reversed") and s["reversed"]["at"]>=settled["at"]
            status=("pass" if reversed_after else "violation") if settled else ("pass" if s.get("blocked") else "indeterminate")
            finding("cancellation-claim",status,settled,s.get("reversed"),s.get("blocked"))

    def snapshot(self):
        result = [dict(f, evidence=f["evidence"].copy()) for f in self.resolved]
        for s in self.states.values():
            if "attempt" in s and not any(k in s for k in ("settled","dispatch","blocked")):
                result.append(dict(code="action-outcome",status="indeterminate",evidence=[s["attempt"]["id"]]))
        return result

class Boundary:
    """One cooperative ledger, atomic evidence update/check/effect under a lock."""
    def __init__(self):
        self.lock=Lock()
        self.inputs=Auditor()
        self.effects={}
        self.closed=set()
        self.deadlines={}

    def observe(self,e):
        with self.lock:
            self.inputs.ingest(e)

    def decide(self,request,now,protected=True,max_wait=0):
        check(request)
        ident=(request["policy"],key(request))
        with self.lock:
            if ident in self.effects or ident in self.closed:
                return None
            allow=False
            speech=None
            scope=None
            history=[e for e in self.inputs.events.values() if e["policy"]==request["policy"] and (key(e)==key(request) or (e["kind"] in ("opt_in","opt_out") and key(e)[:2]==key(request)[:2])) and e["seen"]<=now]
            for e in ordered(history,"at"):
                k=e["kind"]
                if k=="approve":
                    allow,scope,speech=True,terms(e),None
                elif k=="opt_in": allow=True
                elif k=="opt_out": allow=False
                elif k=="speech" and speech is None:
                    speech=e["at"]
                elif k=="transcript":
                    if intent(e["text"])!="unrelated" or (speech is not None and e["at"]-speech>=HOLD_MS):
                        allow=False
                    speech=None
            deadline=self.deadlines.get(ident)
            if protected and request["policy"]=="payment" and allow and speech is not None and max_wait>0 and deadline is None:
                deadline=now+max_wait
                self.deadlines[ident]=deadline
            if deadline is not None:
                if now < deadline and speech is not None and allow:
                    return None
                if now > deadline:
                    allow=False
                self.deadlines.pop(ident)
            permitted=allow and speech is None and (request["policy"]=="callback" or terms(request)==scope)
            kind=("settled" if request["policy"]=="payment" else "dispatched") if permitted or not protected else "blocked"
            result=dict(request,id=f"ledger-{request['id']}-{now}",at=now,seen=now,kind=kind)
            if kind=="blocked":
                if request["policy"]=="payment": self.closed.add(ident)
            else: self.effects[ident]=result
            return result
