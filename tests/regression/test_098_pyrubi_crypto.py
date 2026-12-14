import unittest
from fast_rub.pyrubi.crypto import Cryption

class PyrubiCryptoTests(unittest.TestCase):
    def test_aes_encrypt_decrypt_round_trip(self):
        crypt = Cryption("0123456789abcdef0123456789abcdef")
        for value in ("hello", "Fast Rub", "سلام", ""):
            encrypted = crypt.encrypt(value)
            self.assertNotEqual(encrypted, value)
            self.assertEqual(crypt.decrypt(encrypted), value)
