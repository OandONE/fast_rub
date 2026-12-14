import json
import unittest
from fast_rub.core.mock import MockResponse

class MockResponseTests(unittest.TestCase):
    def test_dict_and_list_payload_contract(self):
        payload = {"status": "OK", "text": "سلام"}
        response = MockResponse(payload)
        self.assertEqual(response.json(), payload)
        self.assertEqual(json.loads(response.text), payload)
        self.assertEqual(response.content, response.text.encode("utf-8"))
        self.assertEqual(int(response.headers["content-length"]), len(response.content))

    def test_http_error_threshold(self):
        MockResponse({}, 399).raise_for_status()
        with self.assertRaises(RuntimeError):
            MockResponse({}, 400).raise_for_status()
