import unittest
from fast_rub import Client

class MockUpdateQueueTests(unittest.IsolatedAsyncioTestCase):
    async def test_get_updates_drains_queue_once(self):
        mock = Client("mock", dry_run=True).mock
        first = mock.enqueue_text(text="one")
        second = mock.enqueue_button(button_id="two")
        response = await mock.send_request("getUpdates")
        self.assertEqual(response["updates"], [first, second])
        self.assertEqual((await mock.send_request("getUpdates"))["updates"], [])

    async def test_clear_removes_requests_sent_and_queued_but_keeps_chats(self):
        mock = Client("mock", dry_run=True).mock
        chat = mock.add_chat("g" + "1" * 31)
        mock.enqueue_text(text="queued")
        await mock.send_request("sendMessage", {"chat_id": chat["chat_id"], "text": "hi"})
        mock.clear()
        self.assertEqual(mock.requests, [])
        self.assertEqual(mock.sent, [])
        self.assertEqual(mock._queue, [])
        self.assertIn(chat["chat_id"], mock.chats)
