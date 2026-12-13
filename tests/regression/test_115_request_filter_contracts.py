import unittest
from fast_rub.utils.request_filter import RequestFilter

class RequestFilterContractsTests(unittest.TestCase):
    def test_required_factory_values_are_validated(self):
        with self.assertRaises(ValueError):
            RequestFilter.api_method()
        with self.assertRaises(TypeError):
            RequestFilter.http_method(1)

    def test_predicate_must_return_boolean(self):
        filt = RequestFilter(lambda context: "yes")
        with self.assertRaises(TypeError):
            filt.matches(method="GET", data={}, url="/")
