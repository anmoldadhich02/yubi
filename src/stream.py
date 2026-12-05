"""Per-call replacement snapshots; ordered events advance one policy transition."""
from .core import AuditState, PRIORITY, check, ordered

class CallHistory:
    def __init__(self):
        self.events = {}
        self.last_order = None
        self.state = AuditState()

    def ingest(self, event):
        eid = event["id"]
        if eid in self.events:
            if self.events[eid] != event:
                raise ValueError("conflicting event id")
            return
        event = event.copy()
        self.events[eid] = event
        position = (event["at"], PRIORITY[event["kind"]], eid)
        if self.last_order is None or position > self.last_order:
            self.state.apply(event)
            self.last_order = position
        else:
            self.state = AuditState()
            for entry in ordered(self.events.values(), "at"):
                self.state.apply(entry)

class ScopedStream:
    def __init__(self):
        self.scopes = {}
        self.id_scopes = {}

    def ingest(self, event):
        check(event)
        scope = (event["call"], event["account"])
        eid = event["id"]
        if eid in self.id_scopes and self.id_scopes[eid] != scope:
            raise ValueError("conflicting event id")
        if scope not in self.scopes:
            self.scopes[scope] = CallHistory()
        history = self.scopes[scope]
        history.ingest(event)
        self.id_scopes[eid] = scope

    def snapshot(self, call, account):
        state = self.scopes[(call, account)].state
        return {"call": call, "account": account, "findings": state.snapshot()}

    def update(self, event):
        self.ingest(event)
        return self.snapshot(event["call"], event["account"])
