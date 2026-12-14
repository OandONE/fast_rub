import unittest
from fast_rub import Client
from fast_rub.utils.request_filter import RequestFilter

class BeforeRequestHooksTests(unittest.IsolatedAsyncioTestCase):
    async def test_matching_hook_can_replace_request_payload(self):
        bot = Client("before-request", dry_run=True)
        seen = []
        @bot.before_send_request(filters=RequestFilter.api_method("sendMessage"))
        def rewrite(data):
            seen.append(data["text"])
            return {**data, "text": "rewritten"}
        @bot.before_send_request(filters=RequestFilter.api_method("getMe"))
        def not_matching(data):
            seen.append("wrong-hook")
        result = await bot._trigger_before_send_request(method="POST", data={"text": "original"}, url="/send", api_method="sendMessage")
        self.assertEqual(result, {"text": "rewritten"})
        self.assertEqual(seen, ["original"])

    async def test_non_mapping_hook_result_is_rejected(self):
        bot = Client("before-request-invalid", dry_run=True)
        bot.before_send_request()(lambda data: "not a mapping")
        with self.assertRaises(TypeError):
            await bot._trigger_before_send_request(method="POST", data={}, url="/", api_method="sendMessage")
