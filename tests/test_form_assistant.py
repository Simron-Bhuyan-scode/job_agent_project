import unittest
from unittest.mock import MagicMock, patch
from form_assistant import safe_fill

class FormAssistantTests(unittest.TestCase):
    def test_skips_unmatched_label(self):
        page = MagicMock()
        page.get_by_label.return_value.count.return_value = 0
        self.assertFalse(safe_fill(page, "Email Address", "example@example.com"))

    def test_never_fills_checkbox(self):
        page = MagicMock()
        loc = page.get_by_label.return_value
        loc.count.return_value = 1
        loc.first.is_visible.return_value = True
        loc.first.evaluate.return_value = "input"
        loc.first.get_attribute.return_value = "checkbox"
        self.assertFalse(safe_fill(page, "Terms", "yes"))
        loc.fill.assert_not_called()

if __name__ == "__main__":
    unittest.main()
