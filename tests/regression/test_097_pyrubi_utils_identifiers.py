import unittest
from fast_rub.pyrubi.utils.utils import Utils

class PyrubiUtilsIdentifierTests(unittest.TestCase):
    def test_phone_number_digits_are_normalized(self):
        self.assertEqual(Utils.phone_number_parser_fa_en("۰۹۱۲۳۴۵۶۷۸۹"), "09123456789")
        self.assertEqual(Utils.phone_number_parse("+۰۹۱۲۳۴۵۶۷۸۹"), "989123456789")

    def test_guid_prefix_is_detected(self):
        self.assertEqual(Utils.getChatTypeByGuid("u0abc"), "User")
