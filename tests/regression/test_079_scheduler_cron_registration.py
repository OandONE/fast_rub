import unittest
from fast_rub.utils.scheduler import Scheduler

class SchedulerCronRegistrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_cron_registers_task_and_normalizes_sunday(self):
        scheduler = Scheduler()
        callback = lambda: None
        self.assertIs(scheduler.add_cron("*/10 * * * 7", callback), callback)
        self.assertEqual(scheduler.count, 1)
        task = scheduler._tasks[0]
        task.cancel()
        await __import__("asyncio").gather(task, return_exceptions=True)
        scheduler.cancel_all()
