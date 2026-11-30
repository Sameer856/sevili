"""Small, transaction-safe store for a single-household prototype."""

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def now():
    return datetime.now(timezone.utc).isoformat()


class Store:
    def __init__(self, path, *, database_url=None, schema=None):
        self.database_url = database_url if database_url is not None else os.getenv("DATABASE_URL", "")
        self.schema = schema or os.getenv("DATABASE_SCHEMA", "public")
        if self.database_url and not self.database_url.startswith(("postgres://", "postgresql://")):
            raise ValueError("DATABASE_URL must be a PostgreSQL connection URL.")
        if not self.database_url:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.path = str(path)
        with self.connect() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS heartbeats (
                    kind TEXT NOT NULL, id TEXT NOT NULL, role TEXT NOT NULL,
                    seen_at TEXT NOT NULL, PRIMARY KEY(kind, id)
                );
                CREATE TABLE IF NOT EXISTS events (
                    id TEXT PRIMARY KEY, created_at TEXT NOT NULL,
                    category TEXT NOT NULL, source TEXT NOT NULL,
                    title TEXT NOT NULL, detail TEXT NOT NULL,
                    confirmed INTEGER NOT NULL, simulated INTEGER NOT NULL,
                    confidence REAL, metadata TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS events_time ON events(created_at);
                CREATE TABLE IF NOT EXISTS alerts (
                    id TEXT PRIMARY KEY, event_id TEXT NOT NULL,
                    created_at TEXT NOT NULL, title TEXT NOT NULL,
                    detail TEXT NOT NULL, priority TEXT NOT NULL,
                    status TEXT NOT NULL, acknowledged_at TEXT,
                    escalated_at TEXT, simulated INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY, pending TEXT
                );
                CREATE TABLE IF NOT EXISTS settings (
                    id INTEGER PRIMARY KEY CHECK (id=1), data TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS requests (
                    id TEXT PRIMARY KEY, payload_hash TEXT NOT NULL,
                    response TEXT NOT NULL, created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS deliveries (
                    alert_id TEXT NOT NULL, role TEXT NOT NULL,
                    delivered_at TEXT NOT NULL, PRIMARY KEY(alert_id, role)
                );
            """)
            db.execute(
                "INSERT OR IGNORE INTO settings VALUES (1, ?)",
                (
                    json.dumps(
                        {
                            "patient_name": "Amma",
                            "caregiver_name": "Family caregiver",
                            "language": "en",
                            "cough_threshold": 3,
                            "escalation_seconds": 120,
                            "secondary_contact": "Secondary caregiver",
                            "retention_days": 30,
                        }
                    ),
                ),
            )

    @contextmanager
    def connect(self):
        if self.database_url:
            from .postgres import connect
            with connect(self.database_url, self.schema) as database:
                yield database
            return
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def event(
        self,
        category,
        source,
        title,
        detail,
        *,
        confirmed=False,
        simulated=False,
        confidence=None,
        metadata=None,
    ):
        item = dict(
            id=str(uuid4()),
            created_at=now(),
            category=category,
            source=source,
            title=title,
            detail=detail,
            confirmed=bool(confirmed),
            simulated=bool(simulated),
            confidence=confidence,
            metadata=metadata or {},
        )
        with self.connect() as db:
            db.execute(
                "INSERT INTO events VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    item["id"],
                    item["created_at"],
                    category,
                    source,
                    title,
                    detail,
                    int(confirmed),
                    int(simulated),
                    confidence,
                    json.dumps(item["metadata"]),
                ),
            )
        return item

    def events(self, limit=1000):
        with self.connect() as db:
            query = "SELECT * FROM events ORDER BY created_at DESC"
            rows = (
                db.execute(query + " LIMIT ?", (limit,)).fetchall()
                if limit
                else db.execute(query).fetchall()
            )
        return [
            dict(
                row,
                confirmed=bool(row["confirmed"]),
                simulated=bool(row["simulated"]),
                metadata=json.loads(row["metadata"]),
            )
            for row in rows
        ]

    def alert(self, event, title, detail, priority="high"):
        item = dict(
            id=str(uuid4()),
            event_id=event["id"],
            created_at=now(),
            title=title,
            detail=detail,
            priority=priority,
            status="pending",
            acknowledged_at=None,
            escalated_at=None,
            simulated=event["simulated"],
        )
        with self.connect() as db:
            db.execute(
                "INSERT INTO alerts VALUES (?,?,?,?,?,?,?,?,?,?)", tuple(item.values())
            )
        return item

    def alerts(self):
        with self.connect() as db:
            receipts = {}
            for receipt in db.execute("SELECT * FROM deliveries"):
                receipts.setdefault(receipt["alert_id"], {})[receipt["role"]] = receipt[
                    "delivered_at"
                ]
            return [
                dict(
                    row,
                    simulated=bool(row["simulated"]),
                    deliveries=receipts.get(row["id"], {}),
                )
                for row in db.execute("SELECT * FROM alerts ORDER BY created_at DESC")
            ]

    def delivered(self, role, ids):
        changed = 0
        with self.connect() as db:
            for alert_id in ids:
                alert = db.execute(
                    "SELECT status FROM alerts WHERE id=?", (alert_id,)
                ).fetchone()
                if not alert or (role == "family" and alert["status"] != "escalated"):
                    continue
                changed += db.execute(
                    "INSERT OR IGNORE INTO deliveries VALUES (?,?,?)",
                    (alert_id, role, now()),
                ).rowcount
        return changed

    def acknowledge(self, alert_id):
        with self.connect() as db:
            result = db.execute(
                "UPDATE alerts SET status='acknowledged', acknowledged_at=? "
                "WHERE id=? AND status!='acknowledged'",
                (now(), alert_id),
            )
            return result.rowcount > 0

    def escalate(self):
        settings = self.settings()
        changed = []
        with self.connect() as db:
            for row in db.execute(
                "SELECT * FROM alerts WHERE status='pending'"
            ).fetchall():
                elapsed = (
                    datetime.now(timezone.utc)
                    - datetime.fromisoformat(row["created_at"])
                ).total_seconds()
                if elapsed >= settings["escalation_seconds"]:
                    result = db.execute(
                        "UPDATE alerts SET status='escalated', escalated_at=? "
                        "WHERE id=? AND status='pending'",
                        (now(), row["id"]),
                    )
                    if result.rowcount:
                        changed.append(row["id"])
        return changed

    def settings(self, value=None):
        with self.connect() as db:
            if value is not None:
                db.execute(
                    "UPDATE settings SET data=? WHERE id=1", (json.dumps(value),)
                )
            return json.loads(
                db.execute("SELECT data FROM settings WHERE id=1").fetchone()[0]
            )

    def cached_request(self, request_id, payload_hash):
        if not request_id:
            return None
        with self.connect() as db:
            row = db.execute(
                "SELECT payload_hash, response FROM requests WHERE id=?", (request_id,)
            ).fetchone()
        if row:
            if row["payload_hash"] != payload_hash:
                raise ValueError(
                    "This request ID was already used for a different update."
                )
            return json.loads(row["response"])
        return None

    def save_request(self, request_id, payload_hash, response):
        if request_id:
            with self.connect() as db:
                db.execute(
                    "INSERT INTO requests VALUES (?,?,?,?)",
                    (request_id, payload_hash, json.dumps(response), now()),
                )

    def pending(self, session_id, value=...):
        with self.connect() as db:
            if value is not ...:
                if value:
                    value = dict(value, _created_at=now())
                    db.execute(
                        "INSERT INTO sessions VALUES (?,?) ON CONFLICT(id) DO UPDATE SET pending=excluded.pending",
                        (session_id, json.dumps(value)),
                    )
                else:
                    db.execute("DELETE FROM sessions WHERE id=?", (session_id,))
            row = db.execute(
                "SELECT pending FROM sessions WHERE id=?", (session_id,)
            ).fetchone()
            result = json.loads(row[0]) if row and row[0] else None
            if (
                result
                and (
                    datetime.now(timezone.utc)
                    - datetime.fromisoformat(result["_created_at"])
                ).total_seconds()
                > 600
            ):
                db.execute("DELETE FROM sessions WHERE id=?", (session_id,))
                return None
            return result

    def clear_demo(self):
        with self.connect() as db:
            db.execute(
                "DELETE FROM requests WHERE json_extract(response, '$.event.simulated') = 1 OR json_extract(response, '$.pending.simulated') = 1"
            )
            db.execute("DELETE FROM alerts WHERE simulated=1")
            db.execute("DELETE FROM events WHERE simulated=1")
            db.execute(
                "DELETE FROM deliveries WHERE alert_id NOT IN (SELECT id FROM alerts)"
            )
            db.execute(
                "DELETE FROM sessions WHERE pending LIKE '%\"simulated\": true%'"
            )

    def prune(self):
        from datetime import timedelta

        cutoff = (
            datetime.now(timezone.utc)
            - timedelta(days=self.settings()["retention_days"])
        ).isoformat()
        with self.connect() as db:
            db.execute("DELETE FROM alerts WHERE created_at < ?", (cutoff,))
            db.execute(
                "DELETE FROM deliveries WHERE alert_id NOT IN (SELECT id FROM alerts)"
            )
            db.execute("DELETE FROM events WHERE created_at < ?", (cutoff,))
            db.execute("DELETE FROM requests WHERE created_at < ?", (cutoff,))
            pending_cutoff = (
                datetime.now(timezone.utc) - timedelta(minutes=10)
            ).isoformat()
            db.execute(
                "DELETE FROM sessions WHERE pending IS NULL OR json_extract(pending, '$._created_at') < ?",
                (pending_cutoff,),
            )

    def heartbeat(self, kind, session_id, role, active):
        with self.connect() as db:
            if active:
                db.execute(
                    "INSERT INTO heartbeats VALUES (?,?,?,?) ON CONFLICT(kind,id) DO UPDATE SET role=excluded.role, seen_at=excluded.seen_at",
                    (kind, session_id, role, now()),
                )
            else:
                db.execute("DELETE FROM heartbeats WHERE kind=? AND id=?", (kind, session_id))

    def active_heartbeats(self, kind, seconds):
        from datetime import timedelta
        cutoff = (datetime.now(timezone.utc) - timedelta(seconds=seconds)).isoformat()
        with self.connect() as db:
            db.execute("DELETE FROM heartbeats WHERE kind=? AND seen_at<?", (kind, cutoff))
            return [dict(row) for row in db.execute("SELECT * FROM heartbeats WHERE kind=?", (kind,))]
