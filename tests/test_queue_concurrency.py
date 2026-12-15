"""Concurrency regression tests for the single-owner persistent SQLite queue."""

import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from job_store import JobStore, QueueFullError


class QueueConcurrencyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ned-queue-race-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.database = self.root / "jobs.sqlite3"
        self.source = self.root / "source.mp4"
        self.source.write_bytes(b"test media")
        self.store = JobStore(self.database)

    def test_concurrent_enqueue_never_exceeds_atomic_capacity(self):
        workers = 8
        capacity = 3
        barrier = threading.Barrier(workers)

        def enqueue_one(index):
            local_store = JobStore(self.database)
            barrier.wait(timeout=10)
            try:
                local_store.enqueue(
                    "render",
                    self.source,
                    self.root / f"output-{index}.mp4",
                    {},
                    max_pending=capacity,
                )
                return "accepted"
            except QueueFullError:
                return "full"

        with ThreadPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(enqueue_one, range(workers)))

        self.assertEqual(results.count("accepted"), capacity)
        self.assertEqual(results.count("full"), workers - capacity)
        self.assertEqual(self.store.pending_count(), capacity)

    def test_competing_workers_cannot_claim_two_jobs_at_once(self):
        for index in range(3):
            self.store.enqueue(
                "render",
                self.source,
                self.root / f"queued-{index}.mp4",
                {},
            )

        workers = 6
        barrier = threading.Barrier(workers)

        def claim_one(_):
            local_store = JobStore(self.database)
            barrier.wait(timeout=10)
            return local_store.claim_next()

        with ThreadPoolExecutor(max_workers=workers) as pool:
            claims = list(pool.map(claim_one, range(workers)))

        successful_claims = [job for job in claims if job is not None]
        self.assertEqual(len(successful_claims), 1)
        self.assertEqual(self.store.pending_count(), 3)
        self.assertEqual(
            sum(1 for job in self.store.list_queued() if job["state"] == "queued"),
            2,
        )


    def test_stress_concurrent_enqueue_and_progress_updates(self):
        workers = 24
        capacity = 7
        barrier = threading.Barrier(workers)

        def enqueue_one(index):
            local_store = JobStore(self.database)
            barrier.wait(timeout=15)
            try:
                local_store.enqueue(
                    "render",
                    self.source,
                    self.root / f"stress-output-{index}.mp4",
                    {"index": index},
                    max_pending=capacity,
                )
                return True
            except QueueFullError:
                return False

        with ThreadPoolExecutor(max_workers=workers) as pool:
            accepted = list(pool.map(enqueue_one, range(workers)))

        self.assertEqual(sum(accepted), capacity)
        self.assertEqual(self.store.pending_count(), capacity)

        claimed = self.store.claim_next()
        self.assertIsNotNone(claimed)
        job_id = claimed["id"]
        update_workers = 12
        updates_per_worker = 25

        def update_many(worker_index):
            local_store = JobStore(self.database)
            for step in range(updates_per_worker):
                value = 1 + ((worker_index * updates_per_worker + step) % 98)
                local_store.update_progress(job_id, value)

        with ThreadPoolExecutor(max_workers=update_workers) as pool:
            list(pool.map(update_many, range(update_workers)))

        final_job = self.store.get(job_id)
        self.assertEqual(final_job["state"], "running")
        self.assertGreaterEqual(final_job["progress"], 1)
        self.assertLessEqual(final_job["progress"], 99)
        with self.store._connect() as db:
            integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
        self.assertEqual(integrity, "ok")


if __name__ == "__main__":
    unittest.main()
