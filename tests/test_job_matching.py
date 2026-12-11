import unittest
from job_matching import match_job, rank_jobs, validate_profile

PROFILE = {
    "application_ready": True,
    "facts": [
        {"category": "skills", "field": "Programming", "value": "Python, Java, C++, JavaScript/TypeScript"},
        {"category": "skills", "field": "AI / ML", "value": "PyTorch, TensorFlow, Scikit-Learn"},
        {"category": "skills", "field": "Data / Backend", "value": "Spring Boot, FastAPI, Kafka, Redis"},
        {"category": "skills", "field": "Frontend", "value": "React.js, Angular, TypeScript"},
        {"category": "skills", "field": "Cloud / DevOps", "value": "Docker, Kubernetes, Git, Linux"},
        {"category": "skills", "field": "Databases", "value": "PostgreSQL, SQLite"},
    ],
}
class JobMatchingTests(unittest.TestCase):
    def test_matches_profile_skills_and_explains_reasons(self):
        result = match_job({
            "title": "Backend Software Engineer",
            "description": "Build Java and Spring Boot services using Kafka, Redis and PostgreSQL. Deploy with Kubernetes.",
        }, PROFILE)
        self.assertGreater(result["technical"], 30)
        self.assertIn("Java", result["matched_skills"])
        self.assertIn("Spring Boot", result["matched_skills"])
        self.assertEqual(result["eligibility_status"], "REVIEW_NEEDED")
        self.assertFalse(result["eligible_to_auto_apply"])
        self.assertTrue(any(reason.startswith("Matched skills:") for reason in result["reasons"]))

    def test_blocks_senior_role_separately_from_technical_score(self):
        result = match_job({
            "title": "Senior Machine Learning Engineer",
            "description": "Python, PyTorch, TensorFlow and Kubernetes. 7+ years of experience.",
        }, PROFILE)
        self.assertEqual(result["eligibility_status"], "BLOCKED")
        self.assertGreater(result["technical"], 0)

    def test_profile_quality_gate_is_required(self):
        invalid = dict(PROFILE, application_ready=False)
        with self.assertRaises(ValueError):
            validate_profile(invalid)

    def test_profile_without_skills_is_rejected(self):
        invalid = {"application_ready": True, "facts": []}
        with self.assertRaises(ValueError):
            match_job({"title": "Software Engineer", "description": "Python"}, invalid)

    def test_rank_sorts_by_fit_and_keeps_blocked_visible(self):
        jobs = [
            {"id": 1, "market": "Singapore", "title": "Marketing Manager", "description": "Marketing"},
            {"id": 2, "market": "Singapore", "title": "Backend Engineer", "description": "Python Java Spring Boot Kafka Kubernetes"},
            {"id": 3, "market": "Japan", "title": "Backend Engineer", "description": "Python Java"},
        ]
        ranked = rank_jobs(jobs, PROFILE, market="Singapore", limit=10)
        self.assertEqual([job["id"] for job, _ in ranked], [2, 1])

if __name__ == "__main__":
    unittest.main()
