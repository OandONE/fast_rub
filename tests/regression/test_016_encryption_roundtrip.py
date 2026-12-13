import unittest
from fast_rub.utils.encryption import Encryption

class EncryptionRoundTripTests(unittest.TestCase):
    def test_ascii_payload_round_trips_across_all_transform_patterns(self):
        for value in ("hello", "Fast Rub 7.0", "0123456789", "!@#$%^&*()"):
            self.assertEqual(Encryption.de(Encryption.en(value)), value)

    def test_empty_payload_round_trips(self):
        self.assertEqual(Encryption.de(Encryption.en("")), "")
