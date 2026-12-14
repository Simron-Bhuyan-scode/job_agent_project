import unittest
from agent import is_browser_profile_in_use_error

class BrowserProfileErrorTests(unittest.TestCase):
    def test_detects_playwright_existing_session_error(self):
        self.assertTrue(is_browser_profile_in_use_error(
            "BrowserType.launch_persistent_context: Opening in existing browser session."
        ))

    def test_detects_profile_lock_error(self):
        self.assertTrue(is_browser_profile_in_use_error("Profile is already in use"))

    def test_does_not_misclassify_other_launch_errors(self):
        self.assertFalse(is_browser_profile_in_use_error("Executable doesn't exist"))

if __name__ == "__main__":
    unittest.main()
