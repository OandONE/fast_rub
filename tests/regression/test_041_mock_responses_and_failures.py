import unittest
from fast_rub import Client

class MockResponseOverrideTests(unittest.IsolatedAsyncioTestCase):
    async def test_manual_response_is_copied(self):
        mock = Client("mock", dry_run=True).mock
        mock.responses["getMe"] = {"bot": {"bot_id": "b1"}}
        result = await mock.send_request("getMe")
        result["bot"]["bot_id"] = "changed"
        self.assertEqual(mock.responses["getMe"]["bot"]["bot_id"], "b1")

    async def test_configured_failure_and_closed_network_raise(self):
        mock = Client("mock", dry_run=True).mock
        mock.fail_methods.add("sendMessage")
        with self.assertRaises(ConnectionError):
            await mock.send_request("sendMessage", {})
        await mock.close()
        with self.assertRaises(RuntimeError):
            await mock.send_request("getMe")
