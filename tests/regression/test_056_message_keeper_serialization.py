import unittest
from fast_rub.db.message_keeper import MessageKeeper

class MessageKeeperSerializationTests(unittest.TestCase):
    def test_nested_values_are_json_serializable(self):
        value = MessageKeeper._make_json_serializable({"items": (1, 2), "meta": {"ok": True}})
        self.assertEqual(value, {"items": [1, 2], "meta": {"ok": True}})

    def test_model_dump_and_named_tuple_are_supported(self):
        class Model:
            def model_dump(self):
                return {"id": 3}
        from collections import namedtuple
        Record = namedtuple("Record", "name value")
        self.assertEqual(MessageKeeper._make_json_serializable(Model()), {"id": 3})
        self.assertEqual(MessageKeeper._make_json_serializable(Record("a", 1)), {"name": "a", "value": 1})
