import asyncio
import unittest
from fast_rub.utils.background import BackgroundManager

class BackgroundManagerTests(unittest.IsolatedAsyncioTestCase):
    async def test_add_and_wait_all_run_coroutine_with_arguments(self):
        manager = BackgroundManager()
        received = []
        async def work(value, *, suffix):
            received.append(value + suffix)
        task = manager.add(work, "fast", suffix="rub")
        await manager.wait_all()
        self.assertTrue(task.done())
        self.assertEqual(received, ["fastrub"])

    async def test_cancel_all_cancels_pending_tasks(self):
        manager = BackgroundManager()
        started = asyncio.Event()
        async def work():
            started.set()
            await asyncio.sleep(10)
        task = manager.add(work)
        await started.wait()
        manager.cancel_all()
        await asyncio.sleep(0)
        self.assertTrue(task.cancelled() or task.done())
