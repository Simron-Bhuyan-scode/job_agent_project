import unittest
from unittest.mock import patch
from job_discovery import collect, matches_market, relevant_title

class DiscoveryTests(unittest.TestCase):
    def test_location_filter(self):
        self.assertTrue(matches_market("Singapore", "Singapore"))
        self.assertFalse(matches_market("Tokyo, Japan", "Singapore"))
        self.assertFalse(matches_market("", "Singapore"))

    def test_title_filter(self):
        self.assertTrue(relevant_title("Software Engineer Intern"))
        self.assertFalse(relevant_title("Account Executive"))

    def test_board_validation(self):
        with self.assertRaises(ValueError):
            collect("greenhouse", "https://evil.example/path")

    @patch("job_discovery.fetch_json")
    def test_greenhouse_parsing(self, fetch):
        fetch.return_value = {"jobs":[{"id":123,"title":"Software Engineer",
            "absolute_url":"https://job-boards.greenhouse.io/example/jobs/123",
            "content":"<p>Python &amp; Kafka</p>",
            "location":{"name":"Singapore"}}]}
        jobs = collect("greenhouse", "example")
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]["description"], "Python & Kafka")
        self.assertEqual(jobs[0]["location"], "Singapore")

    @patch("job_discovery.fetch_json")
    def test_lever_parsing(self, fetch):
        fetch.return_value = [{"id":"abc","text":"ML Engineer",
            "hostedUrl":"https://jobs.lever.co/example/abc",
            "descriptionPlain":"PyTorch",
            "categories":{"location":"Tokyo, Japan"}}]
        jobs = collect("lever", "example")
        self.assertEqual(jobs[0]["title"], "ML Engineer")
        self.assertEqual(jobs[0]["location"], "Tokyo, Japan")

if __name__ == "__main__":
    unittest.main()
