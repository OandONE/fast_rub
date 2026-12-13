import asyncio
import unittest
from fast_rub.utils.scheduler import Scheduler

class SchedulerIntervalTests(unittest.IsolatedAsyncioTestCase):
    async def test_every_registers_and_runs_callback(self):
        scheduler = Scheduler()
        events = asyncio.Event()
        calls = []
        @scheduler.every(seconds=60)
        async def job():
            calls.append("called")
            events.set()
        await asyncio.wait_for(events.wait(), 1)
        self.assertEqual(calls, ["called"])
        self.assertEqual(scheduler.count, 1)
        scheduler.cancel_all()
        await asyncio.sleep(0)
        self.assertEqual(scheduler.count, 0)
