"""Optional SQLite event journal for recovering an auditor between CLI invocations."""
import json
import sqlite3

from .core import check
from .stream import ScopedStream

class JournalStream:
    def __init__(self, path):
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS audit_events (
            seq INTEGER PRIMARY KEY, event_id TEXT NOT NULL UNIQUE, record TEXT NOT NULL
        )""")
        self.stream = ScopedStream()
        self.cursor = 0
        self._catch_up(self.db.execute("SELECT COALESCE(MAX(seq),0) FROM audit_events").fetchone()[0])

    def _catch_up(self, limit):
        for seq, raw in self.db.execute(
            "SELECT seq,record FROM audit_events WHERE seq>? AND seq<=? ORDER BY seq",
            (self.cursor, limit)
        ):
            self.stream.ingest(json.loads(raw))
            self.cursor = seq

    def update(self, event):
        check(event)
        raw = json.dumps(event, sort_keys=True, separators=(",",":"))
        self.db.execute("BEGIN IMMEDIATE")
        try:
            row = self.db.execute("SELECT record FROM audit_events WHERE event_id=?",
                                  (event["id"],)).fetchone()
            if row is None:
                self.db.execute("INSERT INTO audit_events(event_id,record) VALUES(?,?)",
                                (event["id"],raw))
            elif json.loads(row[0]) != event:
                raise ValueError("conflicting event id")
            limit = self.db.execute("SELECT MAX(seq) FROM audit_events").fetchone()[0]
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise
        # Capture the prefix committed by our transaction even if another writer follows.
        self._catch_up(limit)
        return self.stream.snapshot(event["call"], event["account"])

    def close(self):
        self.db.close()
