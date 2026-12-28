import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

from fast_rub.core.stats import StatsTracker


class StatsTrackerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.stats = StatsTracker(str(Path(self.temp.name) / "stats.db"))
        await self.stats.start()

    async def asyncTearDown(self):
        await self.stats.close()
        self.temp.cleanup()

    async def test_track_new_chat_and_increment_existing_chat(self):
        update = SimpleNamespace(chat_id="g" + "1" * 31)
        await self.stats.track(update)
        await self.stats.track(update)

        rows = await self.stats.get_chats()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["chat_id"], update.chat_id)
        self.assertEqual(rows[0]["count"], 2)
        self.assertEqual(rows[0]["today"], 2)
        self.assertEqual(rows[0]["type"], "unknown")

    async def test_daily_counter_resets_when_date_changes(self):
        chat_id = "g" + "2" * 31
        await self.stats.track(SimpleNamespace(chat_id=chat_id))
        yesterday = (datetime.now().date() - timedelta(days=1)).isoformat()
        await self.stats._db.update(
            "chat_stats",
            {"last_date": yesterday, "today_count": 8},
            {"chat_id": chat_id},
        )

        await self.stats.track(SimpleNamespace(chat_id=chat_id))
        row = (await self.stats.get_chats())[0]
        self.assertEqual(row["count"], 2)
        self.assertEqual(row["today"], 1)

    async def test_missing_database_and_empty_chat_are_ignored(self):
        empty = StatsTracker(str(Path(self.temp.name) / "unused.db"))
        self.assertEqual(await empty.get_summary(), {})
        self.assertEqual(await empty.get_chats(), [])
        await empty.track(SimpleNamespace(chat_id="g" + "3" * 31))
        await self.stats.track(SimpleNamespace(chat_id=""))
        self.assertEqual(await self.stats.get_chats(), [])

    async def test_summary_search_sort_and_reset(self):
        for chat_id in ("g" + "a" * 31, "c" + "b" * 31):
            await self.stats.track(SimpleNamespace(chat_id=chat_id))
        await self.stats.track(SimpleNamespace(chat_id="g" + "a" * 31))
        await self.stats._db.update(
            "chat_stats",
            {"title": "Alpha room", "chat_type": "Group"},
            {"chat_id": "g" + "a" * 31},
        )
        await self.stats._db.update(
            "chat_stats",
            {"title": "Beta channel", "chat_type": "Channel"},
            {"chat_id": "c" + "b" * 31},
        )

        summary = await self.stats.get_summary()
        self.assertEqual(summary["total_chats"], 2)
        self.assertEqual(summary["total_messages"], 3)
        self.assertEqual(summary["today_messages"], 3)

        by_today = await self.stats.get_chats(sort_by="today")
        self.assertEqual(by_today[0]["title"], "Alpha room")
        by_title = await self.stats.get_chats(sort_by="title")
        self.assertEqual(by_title[0]["title"], "Alpha room")
        self.assertEqual(
            [item["title"] for item in await self.stats.get_chats(search=" BETA ")],
            ["Beta channel"],
        )
        self.assertEqual(
            [item["title"] for item in await self.stats.get_chats(search="bbbb")],
            ["Beta channel"],
        )

        await self.stats.reset()
        await self.stats.reset()
        self.assertEqual((await self.stats.get_summary())["total_chats"], 0)
        self.assertEqual(await self.stats.get_chats(), [])

    async def test_enrichment_uses_chat_title_and_type_and_clears_guard(self):
        chat_id = "g" + "c" * 31

        class Client:
            async def get_chat(self, requested_id):
                self.asserted_id = requested_id
                return SimpleNamespace(chat_id=requested_id, title="Example group")

        self.stats.attach_client(Client())
        await self.stats.track(SimpleNamespace(chat_id=chat_id))
        for _ in range(10):
            await __import__("asyncio").sleep(0)
            rows = await self.stats.get_chats()
            if rows and rows[0]["title"] == "Example group":
                break

        row = (await self.stats.get_chats())[0]
        self.assertEqual(row["title"], "Example group")
        self.assertEqual(row["type"], "Group")
        self.assertNotIn(chat_id, self.stats._enriching)

    async def test_enrichment_failure_is_isolated_and_guard_is_cleared(self):
        chat_id = "g" + "d" * 31

        class BrokenClient:
            async def get_chat(self, _chat_id):
                raise RuntimeError("offline")

        self.stats.attach_client(BrokenClient())
        self.stats._enriching.add(chat_id)
        await self.stats._enrich(chat_id)
        self.assertNotIn(chat_id, self.stats._enriching)


if __name__ == "__main__":
    unittest.main()
