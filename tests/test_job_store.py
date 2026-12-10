import tempfile
import time
import unittest
from pathlib import Path

from job_store import JobStore


class PersistentJobStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ned-job-store-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db = self.root / "jobs.sqlite3"
        self.source = self.root / "source.mp4"
        self.source.write_bytes(b"authorized test media")
        self.output = self.root / "result.mp4"
        self.store = JobStore(self.db)

    def test_job_survives_store_recreation_and_can_be_claimed(self):
        created = self.store.enqueue("render", self.source, self.output, {"start": 0, "end": 5})
        reopened = JobStore(self.db)
        self.assertEqual(reopened.get(created["id"])["state"], "queued")
        claimed = reopened.claim_next()
        self.assertEqual(claimed["id"], created["id"])
        self.assertEqual(claimed["state"], "running")

    def test_progress_and_cancel_are_persisted(self):
        job = self.store.enqueue("render", self.source, self.output, {})
        self.store.claim_next()
        self.store.update_progress(job["id"], 43)
        self.assertEqual(self.store.get(job["id"])["progress"], 43)
        cancelled = self.store.request_cancel(job["id"])
        self.assertTrue(cancelled["cancel_requested"])
        self.assertTrue(self.store.cancel_requested(job["id"]))

    def test_queued_job_can_be_cancelled_without_claiming(self):
        job = self.store.enqueue("render", self.source, self.output, {})
        result = self.store.request_cancel(job["id"])
        self.assertEqual(result["state"], "cancelled")
        self.assertIsNone(self.store.claim_next())

    def test_restart_recovery_requeues_running_job(self):
        job = self.store.enqueue("render", self.source, self.output, {})
        self.store.claim_next()
        with self.store._connect() as db:
            db.execute("UPDATE jobs SET heartbeat_at=? WHERE id=?", (time.time() - 60, job["id"]))
        restarted = JobStore(self.db)
        self.assertEqual(restarted.recover_interrupted(), {"requeued": 1, "failed": 0})
        recovered = restarted.get(job["id"])
        self.assertEqual(recovered["state"], "queued")
        self.assertEqual(recovered["progress"], 0)

    def test_restart_recovery_preserves_cancel_request(self):
        job = self.store.enqueue("render", self.source, self.output, {})
        self.store.claim_next()
        self.store.request_cancel(job["id"])
        with self.store._connect() as db:
            db.execute("UPDATE jobs SET heartbeat_at=? WHERE id=?", (time.time() - 60, job["id"]))
        self.assertEqual(self.store.recover_interrupted(), {"requeued": 0, "failed": 0})
        recovered = self.store.get(job["id"])
        self.assertEqual(recovered["state"], "cancelled")
        self.assertTrue(recovered["cancel_requested"])
        self.assertIsNotNone(recovered["finished_at"])

    def test_graceful_shutdown_preserves_cancel_request(self):
        job = self.store.enqueue("render", self.source, self.output, {})
        self.store.claim_next()
        self.store.request_cancel(job["id"])
        result = self.store.requeue_after_shutdown(job["id"])
        self.assertEqual(result["state"], "cancelled")
        self.assertTrue(result["cancel_requested"])

    def test_pending_limit_is_enforced_atomically(self):
        from job_store import QueueFullError
        self.store.enqueue("render", self.source, self.output, {}, max_pending=1)
        with self.assertRaises(QueueFullError):
            self.store.enqueue("render", self.source, self.output, {}, max_pending=1)
        self.assertEqual(self.store.pending_count(), 1)
        claimed = self.store.claim_next()
        self.assertEqual(claimed["state"], "running")
        with self.assertRaises(QueueFullError):
            self.store.enqueue("render", self.source, self.output, {}, max_pending=1)

    def test_restart_recovery_fails_missing_input_safely(self):
        job = self.store.enqueue("render", self.root / "missing.mp4", self.output, {})
        self.store.claim_next()
        with self.store._connect() as db:
            db.execute("UPDATE jobs SET heartbeat_at=? WHERE id=?", (time.time() - 60, job["id"]))
        self.assertEqual(self.store.recover_interrupted(), {"requeued": 0, "failed": 1})
        failed = self.store.get(job["id"])
        self.assertEqual(failed["state"], "failed")
        self.assertEqual(failed["error_code"], "INPUT_MISSING")


    def test_live_worker_heartbeat_is_not_recovered_by_second_server(self):
        job = self.store.enqueue("render", self.source, self.output, {})
        self.store.claim_next()
        restarted = JobStore(self.db)
        self.assertEqual(restarted.recover_interrupted(), {"requeued": 0, "failed": 0})
        self.assertEqual(restarted.get(job["id"])["state"], "running")

    def test_graceful_shutdown_requeues_running_job_immediately(self):
        job = self.store.enqueue("render", self.source, self.output, {})
        self.store.claim_next()
        restarted = JobStore(self.db)
        self.assertEqual(restarted.requeue_after_shutdown(job["id"])["state"], "queued")
        self.assertEqual(restarted.claim_next()["id"], job["id"])

    def test_expired_terminal_job_is_pruned(self):
        job = self.store.enqueue("render", self.source, self.output, {})
        self.store.claim_next()
        self.store.finish(job["id"], "succeeded")
        with self.store._connect() as db:
            db.execute("UPDATE jobs SET finished_at=? WHERE id=?", (time.time() - 7200, job["id"]))
        expired = self.store.prune_expired(retention_seconds=3600)
        self.assertEqual(len(expired), 1)
        self.assertEqual(expired[0]["id"], job["id"])
        self.assertIsNone(self.store.get(job["id"]))

    def test_all_media_paths_includes_every_retained_job(self):
        job = self.store.enqueue("render", self.source, self.output, {})
        paths = self.store.all_media_paths()
        self.assertIn(str(self.source), paths)
        self.assertIn(str(self.output), paths)
        self.assertEqual(len(paths), 2)
        self.assertIsNotNone(self.store.get(job["id"]))

    def test_terminal_state_validation(self):
        job = self.store.enqueue("render", self.source, self.output, {})
        self.store.claim_next()
        with self.assertRaises(ValueError):
            self.store.finish(job["id"], "queued")
        self.assertEqual(self.store.finish(job["id"], "succeeded")["state"], "succeeded")


if __name__ == "__main__":
    unittest.main()
