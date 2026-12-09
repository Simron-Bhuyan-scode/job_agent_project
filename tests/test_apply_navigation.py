import unittest
from unittest.mock import MagicMock
from apply_navigation import advance_to_application, _select_apply_candidate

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


    def test_choose_primary_apply_now_over_generic_apply(self):
        primary = {"info": {"text": "Apply Now", "aria": "", "title": "",
                            "href": "https://careers.example/apply/123", "tag": "a", "region": "main"}}
        secondary = {"info": {"text": "Apply", "aria": "",
                              "href": "https://careers.example/search", "tag": "button", "region": "nav"}}
        self.assertIs(_select_apply_candidate([secondary, primary]), primary)

    def test_ambiguous_equal_apply_controls_not_selected(self):
        one = {"info": {"text": "Apply Now", "aria": "",
                        "href": "https://careers.example/a", "tag": "a", "region": ""}}
        two = {"info": {"text": "Apply Now", "aria": "",
                        "href": "https://careers.example/b", "tag": "a", "region": ""}}
        self.assertIsNone(_select_apply_candidate([one, two]))

if __name__ == "__main__":
    unittest.main()
