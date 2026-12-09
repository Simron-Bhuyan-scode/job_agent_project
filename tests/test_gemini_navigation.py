import os
import unittest
from unittest.mock import patch
from gemini_navigation import SAFE_CREATE, DENY, gemini_choose_account_candidate, _is_capacity_error, _model_fallbacks

class GeminiNavigationTests(unittest.TestCase):
    def test_allowlist_only_account_creation_labels(self):
        self.assertRegex("Create an account", SAFE_CREATE)
        self.assertRegex("Register now", SAFE_CREATE)
        self.assertRegex("Sign up", SAFE_CREATE)
        self.assertIsNone(SAFE_CREATE.search("Continue"))
        self.assertIsNone(SAFE_CREATE.search("Apply Now"))

    def test_dangerous_labels_are_denied(self):
        for label in ("Submit application", "Accept terms", "Sign in", "Log in"):
            self.assertRegex(label, DENY)

    @patch.dict(os.environ, {}, clear=True)
    def test_missing_api_key_disables_gemini(self):
        item = {"label": "Create an account", "role": "link", "href": ""}
        self.assertIsNone(gemini_choose_account_candidate([item]))


    def test_503_detected_as_capacity_error(self):
        self.assertTrue(_is_capacity_error("503 UNAVAILABLE: high demand"))
        self.assertFalse(_is_capacity_error("400 INVALID_ARGUMENT"))

    def test_flash_lite_is_fallback(self):
        self.assertEqual(_model_fallbacks("gemini-3.8-flash"),
                         ["gemini-3.8-flash", "gemini-3.5-flash-lite"])
        self.assertEqual(_model_fallbacks("gemini-3.5-flash-lite"),
                         ["gemini-3.5-flash-lite"])

if __name__ == "__main__":
    unittest.main()
