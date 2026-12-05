"""Replacement snapshots scoped to a call and account; compatible with late delivery."""
from .core import Auditor, check

class ScopedStream:
    def __init__(self):
        self.scopes = {}
        self.id_scopes = {}

    def update(self, event):
        check(event)
        scope = (event["call"], event["account"])
        eid = event["id"]
        if eid in self.id_scopes and self.id_scopes[eid] != scope:
            raise ValueError("conflicting event id")
        if scope not in self.scopes:
            self.scopes[scope] = Auditor()
        auditor = self.scopes[scope]
        auditor.ingest(event)
        self.id_scopes[eid] = scope
        return {"call": scope[0], "account": scope[1], "findings": auditor.findings()}
