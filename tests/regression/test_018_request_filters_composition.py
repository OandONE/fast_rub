import unittest
from fast_rub.utils.request_filter import RequestFilter

class RequestFilterCompositionTests(unittest.TestCase):
    def test_url_and_payload_predicates(self):
        request = dict(method="POST", api_method="sendMessage", data={"chat_id": "b1", "text": "hi"}, url="https://api.test/v1/send")
        self.assertTrue(RequestFilter.url_contains("/send").matches(**request))
        self.assertTrue(RequestFilter.url_startswith("https://api.test").matches(**request))
        self.assertTrue(RequestFilter.data_has("chat_id", "text").matches(**request))
        self.assertTrue(RequestFilter.data_equals("text", "hi").matches(**request))

    def test_boolean_composition_and_invalid_predicates(self):
        yes = RequestFilter(lambda _: True)
        no = RequestFilter(lambda _: False)
        self.assertTrue((yes & ~no).matches(method="GET", data={}, url="/"))
        self.assertFalse((yes & no).matches(method="GET", data={}, url="/"))
        with self.assertRaises(TypeError):
            RequestFilter(lambda _: 1).matches(method="GET", data={}, url="/")
