import unittest
from unittest.mock import MagicMock
from apply_navigation import advance_to_application

class ApplyNavigationTests(unittest.TestCase):
    def test_no_apply_button_leaves_page(self):
        page = MagicMock()
        page.locator.return_value.count.return_value = 0
        context = MagicMock()
        context.pages = [page]
        self.assertIs(advance_to_application(page, context), page)
        page.locator.return_value.nth.return_value.click.assert_not_called()


    def test_existing_registration_form_is_not_clicked(self):
        page = MagicMock()
        page.locator.return_value.count.return_value = 2
        context = MagicMock()
        context.pages = [page]
        from apply_navigation import advance_to_registration
        self.assertIs(advance_to_registration(page, context), page)

if __name__ == "__main__":
    unittest.main()
