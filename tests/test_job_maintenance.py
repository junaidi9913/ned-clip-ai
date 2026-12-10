import asyncio
import os
import tempfile
import time
import unittest
from pathlib import Path

from job_maintenance import await_with_heartbeat, cleanup_orphan_workdirs


class JobMaintenanceTests(unittest.IsolatedAsyncioTestCase):
    async def test_long_task_refreshes_heartbeat_until_complete(self):
        touches = []

        async def long_operation():
            await asyncio.sleep(0.045)
            return "transcript"

        result = await await_with_heartbeat(
            long_operation(), lambda: touches.append(time.monotonic()),
            interval_seconds=0.01,
        )

        self.assertEqual(result, "transcript")
        self.assertGreaterEqual(len(touches), 2)

    async def test_worker_cancellation_propagates(self):
        started = asyncio.Event()
        release = asyncio.Event()

        async def long_operation():
            started.set()
            await release.wait()
            return "finished"

        task = asyncio.create_task(
            await_with_heartbeat(long_operation(), lambda: None, interval_seconds=0.01)
        )
        await started.wait()
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        release.set()
        await asyncio.sleep(0)

    async def test_cleanup_removes_only_old_unreferenced_job_directories(self):
        with tempfile.TemporaryDirectory(prefix="ned-maintenance-") as temp:
            root = Path(temp) / "jobs"
            root.mkdir()
            orphan = root / ("analysis-" + "a" * 32)
            retained = root / ("b" * 32)
            recent = root / ("c" * 32)
            for directory in (orphan, retained, recent):
                directory.mkdir()
                (directory / "source.mp4").write_bytes(b"source")

            old_time = time.time() - 7200
            for directory in (orphan, retained):
                os.utime(directory, (old_time, old_time))
                os.utime(directory / "source.mp4", (old_time, old_time))

            removed = cleanup_orphan_workdirs(
                root,
                [retained / "source.mp4"],
                min_age_seconds=3600,
            )

            self.assertEqual(removed, [orphan])
            self.assertFalse(orphan.exists())
            self.assertTrue(retained.exists())
            self.assertTrue(recent.exists())


if __name__ == "__main__":
    unittest.main()
