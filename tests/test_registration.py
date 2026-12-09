import unittest
from registration import generate_password

class RegistrationTests(unittest.TestCase):
    def test_password_meets_screenshot_constraints(self):
        for _ in range(100):
            value = generate_password()
            self.assertGreaterEqual(len(value), 8)
            self.assertLessEqual(len(value), 18)
            self.assertTrue(value.isascii())
            self.assertFalse(any(ch.isspace() for ch in value))
            self.assertTrue(any(ch.isupper() for ch in value))
            self.assertTrue(any(ch.islower() for ch in value))
            self.assertTrue(any(not ch.isalpha() for ch in value))

    def test_invalid_length_rejected(self):
        for length in (7, 19):
            with self.assertRaises(ValueError):
                generate_password(length)

if __name__ == "__main__":
    unittest.main()
