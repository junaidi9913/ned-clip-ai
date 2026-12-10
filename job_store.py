"""SQLite-backed persistent job records and queue primitives for NED Clip AI.

SQLite transactions make claiming and state changes safe across API processes that
share the same database file. The media worker is intentionally implemented in app.py.
"""
import json
import os
import sqlite3
import time
import uuid
from pathlib import Path

DEFAULT_DB = Path(os.getenv("NED_JOB_DB", "data/ned-jobs.sqlite3"))


class QueueFullError(RuntimeError):
    """Raised when the configured pending-job limit has been reached."""



class JobStore:
    def __init__(self, db_path=None):
        self.db_path = Path(db_path or DEFAULT_DB)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(str(self.db_path), timeout=15, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout=15000")
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA synchronous=FULL")
        return connection

    def _initialize(self):
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    state TEXT NOT NULL,
                    progress INTEGER NOT NULL DEFAULT 0,
                    input_path TEXT NOT NULL,
                    output_path TEXT NOT NULL,
                    params_json TEXT NOT NULL,
                    error_code TEXT,
                    cancel_requested INTEGER NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    started_at REAL,
                    finished_at REAL,
                    heartbeat_at REAL
                )
            """)
            columns = {row["name"] for row in db.execute("PRAGMA table_info(jobs)").fetchall()}
            if "heartbeat_at" not in columns:
                db.execute("ALTER TABLE jobs ADD COLUMN heartbeat_at REAL")
            db.execute("CREATE INDEX IF NOT EXISTS jobs_queue_idx ON jobs(state, created_at)")

    def pending_count(self):
        """Count queued and running jobs using the shared persistent database."""
        with self._connect() as db:
            row = db.execute(
                "SELECT COUNT(*) AS total FROM jobs WHERE state IN ('queued', 'running')"
            ).fetchone()
        return int(row["total"])

    def enqueue(self, kind, input_path, output_path, params, max_pending=None):
        job_id = uuid.uuid4().hex
        now = time.time()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if max_pending is not None:
                row = db.execute(
                    "SELECT COUNT(*) AS total FROM jobs WHERE state IN ('queued', 'running')"
                ).fetchone()
                if int(row["total"]) >= max(1, int(max_pending)):
                    db.rollback()
                    raise QueueFullError("Render queue is at capacity")
            db.execute(
                """INSERT INTO jobs
                (id, kind, state, progress, input_path, output_path, params_json,
                 created_at, updated_at)
                VALUES (?, ?, 'queued', 0, ?, ?, ?, ?, ?)""",
                (job_id, kind, str(input_path), str(output_path),
                 json.dumps(params, separators=(",", ":")), now, now),
            )
            db.commit()
        return self.get(job_id)

    def claim_next(self):
        """Atomically claim the oldest queued job; safe for competing workers."""
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT id FROM jobs WHERE state='queued' AND NOT EXISTS (SELECT 1 FROM jobs WHERE state='running') ORDER BY created_at, id LIMIT 1"
            ).fetchone()
            if row is None:
                db.commit()
                return None
            now = time.time()
            changed = db.execute(
                """UPDATE jobs SET state='running', progress=1, started_at=?, updated_at=?, heartbeat_at=?
                WHERE id=? AND state='queued'""", (now, now, now, row["id"])
            ).rowcount
            db.commit()
            return self.get(row["id"]) if changed else None

    def get(self, job_id):
        with self._connect() as db:
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        if row is None:
            return None
        result = dict(row)
        result["params"] = json.loads(result.pop("params_json"))
        result["cancel_requested"] = bool(result["cancel_requested"])
        return result

    def list_queued(self):
        with self._connect() as db:
            rows = db.execute(
                "SELECT id FROM jobs WHERE state='queued' ORDER BY created_at, id"
            ).fetchall()
        return [self.get(row["id"]) for row in rows]

    def update_progress(self, job_id, progress):
        now = time.time()
        with self._connect() as db:
            db.execute(
                """UPDATE jobs SET progress=?, updated_at=?, heartbeat_at=?
                WHERE id=? AND state='running' AND cancel_requested=0""",
                (max(1, min(99, int(progress))), now, now, job_id),
            )
        return self.get(job_id)

    def touch(self, job_id):
        now = time.time()
        with self._connect() as db:
            db.execute(
                "UPDATE jobs SET updated_at=?, heartbeat_at=? WHERE id=? AND state='running'",
                (now, now, job_id),
            )

    def request_cancel(self, job_id):
        now = time.time()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT state FROM jobs WHERE id=?", (job_id,)).fetchone()
            if row is None:
                db.commit()
                return None
            if row["state"] == "queued":
                db.execute(
                    """UPDATE jobs SET state='cancelled', cancel_requested=1,
                    updated_at=?, finished_at=?, heartbeat_at=NULL WHERE id=?""", (now, now, job_id)
                )
            elif row["state"] == "running":
                db.execute(
                    "UPDATE jobs SET cancel_requested=1, updated_at=? WHERE id=?",
                    (now, job_id),
                )
            db.commit()
        return self.get(job_id)

    def finish(self, job_id, state, error_code=None):
        if state not in {"succeeded", "failed", "cancelled"}:
            raise ValueError("Invalid terminal job state")
        now = time.time()
        with self._connect() as db:
            db.execute(
                """UPDATE jobs SET state=?, progress=?, error_code=?, updated_at=?,
                finished_at=?, heartbeat_at=NULL WHERE id=? AND state='running'""",
                (state, 100 if state == "succeeded" else 0, error_code, now, now, job_id),
            )
        return self.get(job_id)

    def recover_interrupted(self, stale_after_seconds=30):
        """Requeue only jobs whose worker heartbeat is stale after process death."""
        recovered = 0
        failed = 0
        now = time.time()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            cutoff = now - max(1, stale_after_seconds)
            rows = db.execute(
                """SELECT id, input_path, cancel_requested FROM jobs WHERE state='running'
                AND (heartbeat_at IS NULL OR heartbeat_at < ?)""", (cutoff,)
            ).fetchall()
            for row in rows:
                if row["cancel_requested"]:
                    db.execute(
                        """UPDATE jobs SET state='cancelled', progress=0, updated_at=?,
                        finished_at=?, heartbeat_at=NULL, cancel_requested=1 WHERE id=?""",
                        (now, now, row["id"]),
                    )
                elif Path(row["input_path"]).is_file():
                    db.execute(
                        """UPDATE jobs SET state='queued', progress=0, started_at=NULL,
                        updated_at=?, heartbeat_at=NULL, cancel_requested=0 WHERE id=?""",
                        (now, row["id"]),
                    )
                    recovered += 1
                else:
                    db.execute(
                        """UPDATE jobs SET state='failed', error_code='INPUT_MISSING',
                        updated_at=?, finished_at=?, heartbeat_at=NULL WHERE id=?""",
                        (now, now, row["id"]),
                    )
                    failed += 1
            db.commit()
        return {"requeued": recovered, "failed": failed}

    def requeue_after_shutdown(self, job_id):
        """Preserve cancellation intent; otherwise release the job lease."""
        now = time.time()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT cancel_requested FROM jobs WHERE id=? AND state='running'",
                (job_id,),
            ).fetchone()
            if row is not None and row["cancel_requested"]:
                db.execute(
                    """UPDATE jobs SET state='cancelled', progress=0, updated_at=?,
                    finished_at=?, heartbeat_at=NULL, cancel_requested=1
                    WHERE id=? AND state='running'""",
                    (now, now, job_id),
                )
            elif row is not None:
                db.execute(
                    """UPDATE jobs SET state='queued', progress=0, started_at=NULL,
                    updated_at=?, heartbeat_at=NULL WHERE id=? AND state='running'""",
                    (now, job_id),
                )
            db.commit()
        return self.get(job_id)

    def prune_expired(self, retention_seconds=86400):
        """Delete terminal records older than retention and return their media paths."""
        cutoff = time.time() - max(3600, int(retention_seconds))
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute(
                """SELECT id, input_path, output_path FROM jobs
                WHERE state IN ('succeeded', 'failed', 'cancelled')
                AND finished_at IS NOT NULL AND finished_at < ?""", (cutoff,)
            ).fetchall()
            for row in rows:
                db.execute("DELETE FROM jobs WHERE id=?", (row["id"],))
            db.commit()
        return [dict(row) for row in rows]

    def all_media_paths(self):
        """Return input/output paths for every retained job, regardless of state."""
        with self._connect() as db:
            rows = db.execute("SELECT input_path, output_path FROM jobs").fetchall()
        return [value for row in rows for value in (row["input_path"], row["output_path"])]

    def cancel_requested(self, job_id):
        job = self.get(job_id)
        return bool(job and job["cancel_requested"])
