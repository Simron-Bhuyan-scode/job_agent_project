import unittest
from resume_intelligence import extract_structured_resume_facts

SAMPLE = """Simron Bhuyan
simronbhuyan@u.nus.edu | +65 81616635 | linkedin.com/in/simronbhuyan

EDUCATION
National University of Singapore (NUS) Aug 2026 - Dec 2027 (expected)
MSc in Artificial Intelligence for Science Singapore
Coursework: Machine Learning, Deep Learning, AI for Optics, Inverse Design of Photonic Structures
IIIT Bhubaneswar Dec 2020 - Jun 2024
BTech in Computer Engineering India; Top 10 in cohort; Merit Scholarship

WORK EXPERIENCE
Dell Technologies — Software Engineer 2 Apr 2025 - Jul 2026
• Developed ML-powered production log analysis, reducing diagnosis time by 80%.
Dell Technologies — Software Engineer 1 Aug 2024 - Mar 2025
• Built Spring Boot microservices using Kafka.
Dell Technologies — Software Development Engineer Intern Jan 2024 - May 2024
• Built a Markdown editor with live preview.

PUBLICATION AND SCIENTIFIC AI
Weed Identification using Deep Learning and Meta-Heuristic Algorithms — IEEE CCIS 2024
• Reported 96.57% classification accuracy.
• NUS ML Applications coursework: studied Raman spectroscopy, butterfly-wing data and materials.
• AI for Optics coursework: studied inverse design of photonic structures.

TECHNICAL PROJECTS
ProBuddy — AI-Powered Applicant Assistance Platform
• Built a multi-agent system with FastAPI and LangChain.
SciLab — Interactive Physics and Chemistry Simulator
• Developed a TypeScript 2D rigid-body physics engine.

TECHNICAL SKILLS
Languages: Python, Java, C++, JavaScript/TypeScript, SQL
AI/ML: PyTorch, TensorFlow, scikit-learn, Pandas, NumPy, LangChain, OpenCV
Backend/Cloud: Spring Boot, FastAPI, Kafka, Redis, REST APIs, Docker, Kubernetes, GitLab CI/CD, Splunk

AWARDS
Dell Hack2Hire — First Prize; Dell Tech Quiz — First Prize
"""

class StructuredResumeFactsTests(unittest.TestCase):
    def test_extracts_both_degrees_and_month_year_dates(self):
        facts = extract_structured_resume_facts(SAMPLE, "master_resume.pdf")
        education = [f for f in facts if f["category"] == "education"]
        self.assertEqual(len(education), 2)
        self.assertTrue(any("Aug 2026" in f["value"] and "Dec 2027" in f["value"] for f in education))
        self.assertTrue(any("Dec 2020" in f["value"] and "Jun 2024" in f["value"] for f in education))

    def test_extracts_three_roles_from_this_resume_without_inventing_a_fourth(self):
        facts = extract_structured_resume_facts(SAMPLE, "master_resume.pdf")
        employment = [f for f in facts if f["category"] == "employment"]
        self.assertEqual(len(employment), 3)
        self.assertTrue(any(f["field"] == "Software Engineer 2" for f in employment))
        self.assertTrue(any(f["field"] == "Software Engineer 1" for f in employment))
        self.assertTrue(any(f["field"] == "Software Development Engineer Intern" for f in employment))

    def test_every_fact_has_exact_source_evidence(self):
        facts = extract_structured_resume_facts(SAMPLE, "master_resume.pdf")
        self.assertGreaterEqual(len(facts), 12)
        for fact in facts:
            self.assertIn(fact["evidence"], SAMPLE)
            self.assertEqual(fact["source"], "master_resume.pdf")

    def test_extracts_publication_projects_skills_and_awards(self):
        facts = extract_structured_resume_facts(SAMPLE, "master_resume.pdf")
        categories = {fact["category"] for fact in facts}
        self.assertTrue({"publication", "project", "skills", "award"}.issubset(categories))
        self.assertTrue(any(f["field"] == "ProBuddy" for f in facts))
        self.assertTrue(any(f["field"] == "SciLab" for f in facts))

    def test_deterministic_profile_survives_qwen_chunk_failure(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from resume_intelligence import build_profile
        from local_llm import OllamaError
        class BrokenLLM:
            model = 'broken-test-model'
            def chat_json(self, system, prompt, schema):
                raise OllamaError('simulated model failure')
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / 'master_resume.pdf'
            pdf.write_bytes(b'%PDF-test')
            target = Path(tmp) / 'candidate_profile.json'
            with patch('resume_intelligence.extract_resume_text', return_value=SAMPLE):
                profile = build_profile(pdf, target, llm=BrokenLLM())
            self.assertGreaterEqual(len(profile['facts']), 12)
            self.assertEqual(profile['llm_chunks_failed'], 1)
            self.assertTrue(target.is_file())

if __name__ == "__main__":
    unittest.main()
