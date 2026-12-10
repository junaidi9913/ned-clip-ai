import asyncio
import unittest
from unittest.mock import AsyncMock, patch

import app as ned_app


class WorkerSupervisorTests(unittest.IsolatedAsyncioTestCase):
    async def test_worker_restarts_after_unexpected_failure(self):
        calls = 0

        async def worker_once_then_cancel():
            nonlocal calls
            calls += 1
            if calls == 1:
                raise RuntimeError("simulated worker crash")
            raise asyncio.CancelledError

        with patch.object(ned_app, "_job_worker", side_effect=worker_once_then_cancel), \
             patch.object(ned_app.asyncio, "sleep", new_callable=AsyncMock) as sleep:
            with self.assertRaises(asyncio.CancelledError):
                await ned_app._supervise_job_worker()

        self.assertEqual(calls, 2)
        sleep.assert_awaited_once_with(1)

    async def test_worker_supervisor_propagates_shutdown_cancellation(self):
        async def cancelled_worker():
            raise asyncio.CancelledError

        with patch.object(ned_app, "_job_worker", side_effect=cancelled_worker), \
             patch.object(ned_app.asyncio, "sleep", new_callable=AsyncMock) as sleep:
            with self.assertRaises(asyncio.CancelledError):
                await ned_app._supervise_job_worker()

        sleep.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
