"""Local-first execution recorder.

Stores recorded executions and events on disk using SQLite (default) with a
JSONL fallback. Designed for local-first operation: no network is required to
record and later inspect an execution.

The recorder is intentionally dependency-light: only the Python standard library
is required.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from .events import AgentEvent, ErrorInfo, ExecutionRecord, utc_now


class Recorder:
    """Records agent executions to local storage.

    Parameters
    ----------
    storage_dir:
        Directory where executions are stored. Defaults to
        ``~/.agentreplay/storage``.
    """

    def __init__(self, storage_dir: str | Path | None = None) -> None:
        if storage_dir is None:
            storage_dir = Path.home() / ".agentreplay" / "storage"
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self._db_path = self.storage_dir / "agentreplay.db"
        self._lock = threading.RLock()
        self._conn: sqlite3.Connection | None = None
        self._init_db()

    # ------------------------------------------------------------------ db
    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
            conn.row_factory = sqlite3.Row
            self._conn = conn
        return self._conn

    def _init_db(self) -> None:
        conn = self._get_conn()
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS executions (
                execution_id   TEXT PRIMARY KEY,
                agent_id       TEXT NOT NULL,
                project_name   TEXT,
                started_at     TEXT NOT NULL,
                ended_at       TEXT,
                status         TEXT NOT NULL DEFAULT 'running',
                total_duration_ms REAL,
                error          TEXT,
                metadata       TEXT
            );
            CREATE TABLE IF NOT EXISTS events (
                event_id       TEXT PRIMARY KEY,
                execution_id   TEXT NOT NULL,
                agent_id       TEXT NOT NULL,
                event_type     TEXT NOT NULL,
                timestamp      TEXT NOT NULL,
                payload        TEXT NOT NULL,
                FOREIGN KEY(execution_id) REFERENCES executions(execution_id)
            );
            CREATE INDEX IF NOT EXISTS idx_events_execution ON events(execution_id);
            CREATE INDEX IF NOT EXISTS idx_events_type ON events(event_type);
            CREATE INDEX IF NOT EXISTS idx_executions_agent ON executions(agent_id);
            CREATE INDEX IF NOT EXISTS idx_executions_started ON executions(started_at);
            """
        )
        conn.commit()

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                self._conn.close()
                self._conn = None

    # ------------------------------------------------------------------ api
    def start_execution(
        self,
        execution_id: str,
        agent_id: str,
        project_name: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ExecutionRecord:
        record = ExecutionRecord(
            execution_id=execution_id,
            agent_id=agent_id,
            project_name=project_name,
            started_at=utc_now(),
            status="running",
            metadata=metadata,
        )
        self._upsert_execution(record)
        return record

    def record_event(self, event: AgentEvent) -> None:
        with self._lock:
            conn = self._get_conn()
            # Auto-create the execution row if it does not exist yet, so events
            # can be recorded before an explicit start_execution call.
            existing = conn.execute(
                "SELECT 1 FROM executions WHERE execution_id = ?",
                (event.execution_id,),
            ).fetchone()
            if existing is None:
                conn.execute(
                    """
                    INSERT INTO executions
                    (execution_id, agent_id, project_name, started_at, ended_at,
                     status, total_duration_ms, error, metadata)
                    VALUES (?, ?, ?, ?, NULL, 'running', NULL, NULL, NULL)
                    """,
                    (
                        event.execution_id,
                        event.agent_id,
                        None,
                        event.timestamp.isoformat(),
                    ),
                )
            conn.execute(
                """
                INSERT OR REPLACE INTO events
                (event_id, execution_id, agent_id, event_type, timestamp, payload)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    event.event_id,
                    event.execution_id,
                    event.agent_id,
                    event.event_type.value,
                    event.timestamp.isoformat(),
                    event.model_dump_json(),
                ),
            )
            conn.commit()

    def finish_execution(
        self,
        execution_id: str,
        status: str = "completed",
        error: ErrorInfo | None = None,
        total_duration_ms: float | None = None,
    ) -> ExecutionRecord | None:
        with self._lock:
            conn = self._get_conn()
            row = conn.execute(
                "SELECT * FROM executions WHERE execution_id = ?", (execution_id,)
            ).fetchone()
            if row is None:
                return None
            ended_at = utc_now().isoformat()
            conn.execute(
                """
                UPDATE executions
                SET status = ?, ended_at = ?, total_duration_ms = ?, error = ?, metadata = ?
                WHERE execution_id = ?
                """,
                (
                    status,
                    ended_at,
                    total_duration_ms,
                    json.dumps(error.model_dump()) if error is not None else None,
                    json.dumps({}) if error is not None else None,
                    execution_id,
                ),
            )
            conn.commit()
            return self.get_execution(execution_id)

    def get_execution(self, execution_id: str) -> ExecutionRecord | None:
        with self._lock:
            conn = self._get_conn()
            row = conn.execute(
                "SELECT * FROM executions WHERE execution_id = ?", (execution_id,)
            ).fetchone()
            if row is None:
                return None
            event_rows = conn.execute(
                "SELECT * FROM events WHERE execution_id = ? ORDER BY timestamp ASC",
                (execution_id,),
            ).fetchall()
            events = [AgentEvent.model_validate_json(r["payload"]) for r in event_rows]
            return ExecutionRecord(
                execution_id=row["execution_id"],
                agent_id=row["agent_id"],
                project_name=row["project_name"],
                started_at=datetime.fromisoformat(row["started_at"]),
                ended_at=(
                    datetime.fromisoformat(row["ended_at"]) if row["ended_at"] else None
                ),
                status=row["status"],
                events=events,
                total_duration_ms=row["total_duration_ms"],
                error=json.loads(row["error"]) if row["error"] else None,
                metadata=json.loads(row["metadata"]) if row["metadata"] else None,
            )

    def list_executions(
        self,
        agent_id: str | None = None,
        project_name: str | None = None,
        status: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[ExecutionRecord]:
        with self._lock:
            conn = self._get_conn()
            query = "SELECT * FROM executions WHERE 1=1"
            params: list[Any] = []
            if agent_id is not None:
                query += " AND agent_id = ?"
                params.append(agent_id)
            if project_name is not None:
                query += " AND project_name = ?"
                params.append(project_name)
            if status is not None:
                query += " AND status = ?"
                params.append(status)
            query += " ORDER BY started_at DESC LIMIT ? OFFSET ?"
            params.extend([limit, offset])
            rows = conn.execute(query, params).fetchall()
            return [self._row_to_record(r) for r in rows]

    def _row_to_record(self, row: sqlite3.Row) -> ExecutionRecord:
        events: list[AgentEvent] = []
        event_rows = self._get_conn().execute(
            "SELECT * FROM events WHERE execution_id = ? ORDER BY timestamp ASC",
            (row["execution_id"],),
        ).fetchall()
        for r in event_rows:
            events.append(AgentEvent.model_validate_json(r["payload"]))
        return ExecutionRecord(
            execution_id=row["execution_id"],
            agent_id=row["agent_id"],
            project_name=row["project_name"],
            started_at=datetime.fromisoformat(row["started_at"]),
            ended_at=(
                datetime.fromisoformat(row["ended_at"]) if row["ended_at"] else None
            ),
            status=row["status"],
            events=events,
            total_duration_ms=row["total_duration_ms"],
            error=json.loads(row["error"]) if row["error"] else None,
            metadata=json.loads(row["metadata"]) if row["metadata"] else None,
        )

    def _upsert_execution(self, record: ExecutionRecord) -> None:
        conn = self._get_conn()
        conn.execute(
            """
            INSERT OR REPLACE INTO executions
            (execution_id, agent_id, project_name, started_at, ended_at, status,
             total_duration_ms, error, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.execution_id,
                record.agent_id,
                record.project_name,
                record.started_at.isoformat(),
                record.ended_at.isoformat() if record.ended_at else None,
                record.status,
                record.total_duration_ms,
                json.dumps(record.error) if record.error else None,
                json.dumps(record.metadata) if record.metadata else None,
            ),
        )
        conn.commit()

    def delete_execution(self, execution_id: str) -> bool:
        with self._lock:
            conn = self._get_conn()
            cur = conn.execute(
                "DELETE FROM executions WHERE execution_id = ?", (execution_id,)
            )
            conn.commit()
            return cur.rowcount > 0
