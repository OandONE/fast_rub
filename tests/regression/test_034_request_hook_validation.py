import unittest
from fast_rub import Client
from fast_rub.utils.request_filter import RequestFilter

class RequestHookValidationTests(unittest.TestCase):
    def setUp(self):
        self.bot = Client("hooks", dry_run=True)

    def test_invalid_hook_filters_are_rejected_early(self):
        with self.assertRaises(TypeError):
            self.bot.before_send_request(filters=lambda _: True)
        with self.assertRaises(TypeError):
            self.bot.after_send_request(filters="send")

    def test_valid_request_filter_is_stored_with_handler(self):
        filt = RequestFilter.api_method("sendMessage")
        @self.bot.before_send_request(filters=filt)
        async def inspect_request(*_):
            return None
        self.assertEqual(self.bot._before_send_request_handlers[0]["filters"], filt)
