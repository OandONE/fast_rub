import asyncio
import tempfile
import unittest
from pathlib import Path

from fast_rub.db import DataBase
from fast_rub.utils.scheduler import Scheduler


class SchedulerDailyTimeValidationTests(unittest.TestCase):
    def test_every_rejects_invalid_daily_times_immediately(self):
        invalid_times = (
            "",
            "8",
            "08:00:00",
            "24:00",
            "12:60",
            "-1:00",
            "08:xx",
            " 08:00",
        )
        for value in invalid_times:
            with self.subTest(value=value):
                with self.assertRaises((TypeError, ValueError)):
                    Scheduler().every(at=value)

    def test_every_rejects_non_string_daily_time(self):
        with self.assertRaises(TypeError):
            Scheduler().every(at=800)

    def test_every_rejects_interval_components_with_daily_time(self):
        with self.assertRaisesRegex(ValueError, "cannot be combined"):
            Scheduler().every(seconds=1, at="08:00")

    def test_every_rejects_non_integer_interval_components(self):
        for value in (1.5, True, "1"):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    Scheduler().every(seconds=value)

    def test_every_accepts_valid_daily_time(self):
        self.assertTrue(callable(Scheduler().every(at="08:00")))
        self.assertTrue(callable(Scheduler().every(at="8:00")))


class SchedulerSyncCallbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_every_runs_synchronous_callback(self):
        scheduler = Scheduler()
        called = asyncio.Event()
        results = []

        def callback():
            results.append("called")
            called.set()

        scheduler.every(seconds=60)(callback)
        task = scheduler._tasks[0]
        try:
            await asyncio.wait_for(called.wait(), timeout=1)
            await asyncio.sleep(0)
            self.assertEqual(results, ["called"])
            self.assertFalse(task.done(), "scheduler task must keep running after a sync callback")
        finally:
            scheduler.cancel_all()
            await asyncio.gather(task, return_exceptions=True)


class DatabaseDeleteSafetyTests(unittest.IsolatedAsyncioTestCase):
    async def test_delete_rejects_empty_or_missing_where_without_deleting_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            db = DataBase(str(Path(directory) / "delete-safety.db"), journal_mode="DELETE")
            try:
                await db.start({"items": {"id": "INTEGER PRIMARY KEY", "name": "TEXT"}})
                await db.write("items", {"id": 1, "name": "one"})
                await db.write("items", {"id": 2, "name": "two"})

                with self.subTest(where_values={}):
                    with self.assertRaisesRegex(ValueError, "at least one WHERE"):
                        await db.delete("items", {})
                with self.subTest(where_values=None):
                    with self.assertRaisesRegex(TypeError, "non-empty dict"):
                        await db.delete("items", None)

                self.assertEqual(await db.len_rows("items"), 2)
            finally:
                await db.close()
