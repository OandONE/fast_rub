import unittest
from fast_rub.core.forms.data_form import DataForm
from fast_rub.core.forms.fields import Choice, Number, Text

class FormFieldDefinitionTests(unittest.TestCase):
    def test_declared_fields_keep_order_and_options(self):
        class Register(DataForm):
            name = Text("Name", min_len=2)
            age = Number("Age", min=1, max=99)
            role = Choice("Role", ["dev", "user"])
        self.assertEqual(Register.get_field_order(), ["name", "age", "role"])
        self.assertEqual(Register.get_fields()["age"].max, 99)
        self.assertEqual(Register.get_fields()["role"].options, ["dev", "user"])

    def test_subclasses_have_independent_field_registry(self):
        class A(DataForm):
            name = Text("Name")
        class B(DataForm):
            age = Number("Age")
        self.assertEqual(list(A.get_fields()), ["name"])
        self.assertEqual(list(B.get_fields()), ["age"])
