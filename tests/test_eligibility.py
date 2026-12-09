import unittest
from eligibility import assess

class EligibilityTests(unittest.TestCase):
    def check(self, title, description=""):
        return assess({"title": title, "description": description})

    def test_senior_with_six_years_blocked_even_with_keyword_match(self):
        result=self.check("Senior Software Engineer", "<p>6+ years of experience. Java Kafka Python</p>")
        self.assertEqual(result["status"], "BLOCKED")
        self.assertGreater(result["technical"], 20)

    def test_phd_intern_blocked(self):
        result=self.check("Research Science Intern (PhD)", "Currently enrolled in a PhD program at Carnegie Mellon")
        self.assertEqual(result["status"], "BLOCKED")

    def test_phd_required_in_description(self):
        result=self.check("AI Research Scientist", "You hold a PhD in Computer Science")
        self.assertEqual(result["status"], "BLOCKED")

    def test_junior_role_remains_review(self):
        result=self.check("Software Engineer Intern", "Python and Kubernetes")
        self.assertEqual(result["status"], "REVIEW_NEEDED")
        self.assertFalse(result["eligible_to_auto_apply"])

    def test_mixed_seniority_title_is_reviewable(self):
        result=self.check("Senior Research Engineer / Research Engineer, Hub of the Future")
        self.assertEqual(result["status"], "REVIEW_NEEDED")
        self.assertTrue(any("Mixed senior" in x for x in result["reasons"]))

    def test_japanese_language_required(self):
        result=self.check("Backend Engineer", "Business-level Japanese required")
        self.assertEqual(result["status"], "BLOCKED")

if __name__ == "__main__":
    unittest.main()
