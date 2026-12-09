import unittest
from unittest.mock import patch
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


    @patch("builtins.input", return_value="NO")
    def test_register_not_clicked_without_consent(self, _):
        from unittest.mock import MagicMock
        from registration import click_register_after_consent
        page = MagicMock()
        self.assertFalse(click_register_after_consent(page))
        page.get_by_role.assert_not_called()

if __name__ == "__main__":
    unittest.main()
