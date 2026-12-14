import unittest
from fast_rub.utils.request_filter import RequestFilter

class RequestFilterMethodTests(unittest.TestCase):
    def test_api_method_is_exact_and_case_sensitive(self):
        filt = RequestFilter.api_method("getUpdates", "sendMessage")
        self.assertTrue(filt.matches(method="POST", api_method="getUpdates", data={}, url="/"))
        self.assertFalse(filt.matches(method="POST", api_method="getupdates", data={}, url="/"))

    def test_http_method_is_case_insensitive(self):
        self.assertTrue(RequestFilter.http_method("POST").matches(method="post", data={}, url="/"))
        self.assertFalse(RequestFilter.http_method("GET").matches(method="POST", data={}, url="/"))
