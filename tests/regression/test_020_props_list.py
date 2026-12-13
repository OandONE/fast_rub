import unittest
from fast_rub.types.props import props

class PropsListTests(unittest.TestCase):
    def test_list_items_can_be_wrapped_and_converted(self):
        value = props([{"x": 1}, [2, 3]])
        self.assertEqual(value.__getitem_list__(0).x, 1)
        self.assertEqual(value.__getitem_list__(1).__getitem_list__(0), 2)
        value.__setitem_list__(0, {"y": 4})
        self.assertEqual(value.to_dict()[0], {"y": 4})

    def test_wrong_container_operations_raise(self):
        with self.assertRaises(TypeError):
            _ = props([1])["x"]
        with self.assertRaises(TypeError):
            _ = props({"x": 1}).__getitem_list__(0)
        with self.assertRaises(TypeError):
            props("not a dict or list")
