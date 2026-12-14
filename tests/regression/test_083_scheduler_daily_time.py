import asyncio
import unittest
from datetime import datetime
from unittest.mock import AsyncMock, patch
from fast_rub.utils.scheduler import Scheduler

class SchedulerDailyTimeTests(unittest.IsolatedAsyncioTestCase):
    async def test_daily_schedule_waits_until_the_next_occurrence(self):
        class FixedDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2026, 1, 1, 10, 0, 0)
        sleep = AsyncMock(side_effect=asyncio.CancelledError)
        scheduler = Scheduler()
        async def job():
            self.fail("job must not run before scheduled time")
        with patch("fast_rub.utils.scheduler.datetime", FixedDateTime), patch("fast_rub.utils.scheduler.asyncio.sleep", sleep):
            with self.assertRaises(asyncio.CancelledError):
                await scheduler._run_daily_at(job, "11:00")
        sleep.assert_awaited_once()
        self.assertEqual(sleep.await_args.args[0], 3600)
