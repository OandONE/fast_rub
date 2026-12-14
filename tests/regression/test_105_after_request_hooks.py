import unittest
from fast_rub import Client
from fast_rub.utils.request_filter import RequestFilter

class AfterRequestHooksTests(unittest.IsolatedAsyncioTestCase):
    async def test_matching_after_hook_receives_result_and_context(self):
        bot = Client("after-request", dry_run=True)
        received = []
        @bot.after_send_request(filters=RequestFilter.api_method("getMe"))
        def hook(result, data, api_method):
            received.append((result["status"], data["x"], api_method))
        @bot.after_send_request(filters=RequestFilter.api_method("sendMessage"))
        def skipped(result):
            received.append(("unexpected",))
        await bot._trigger_after_send_request(method="POST", data={"x": 1}, url="/", api_method="getMe", result={"status": "OK"})
        self.assertEqual(received, [("OK", 1, "getMe")])
