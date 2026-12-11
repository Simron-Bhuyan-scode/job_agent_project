import unittest
from resume_intelligence import extract_structured_resume_facts

SAMPLE = """Simron Bhuyan
simronbhuyan@u.nus.edu       +65 81616635     linkedin.com/in/simronbhuyan

EDUCATION
National University of Singapore (NUS) Aug 2026 – Dec 2027
MSc in Artificial Intelligence for Science Singapore
• Relevant Study Areas: Machine Learning, Artificial Intelligence, Deep Learning, AI for Optics
International Institute of Information Technology (IIIT), Bhubaneswar Dec 2020 – Jun 2024
Bachelor of Technology in Computer Engineering India
• (Top 10 in cohort)
• Merit Scholarship Recipient and Top Scorer in Mathematics

PUBLICATION
Weed Identification using Deep Learning and Meta-Heuristic Algorithms Dec 2024
IEEE International Conference on Communication, Control and Intelligent Systems (CCIS)
• Achieved 96.57% classification accuracy.

WORK EXPERIENCE
Software Engineer 2 Apr 2025 – Jul 2026
Dell Technologies, Bangalore, India
Tech Stack: Java, Spring Boot, Python, React, Kafka, Redis, Kubernetes
• Designed an ML-powered production log analysis system, reducing incident diagnosis time by 80%.
Software Engineer 1 Aug 2024 – Mar 2025
Dell Technologies, Hyderabad, India
Tech Stack: Java, Spring Boot, Python, React, Kafka, Redis
• Built scalable event-driven Spring Boot microservices using Kafka.
Software Development Engineer Intern Jan 2024 – May 2024
Dell Technologies, Hyderabad, India
Tech Stack: Java, Spring Boot, Angular, REST APIs, PCF, Git
• Developed the What's New feature and a Markdown editor with live preview.
Undergraduate Intern May 2023 – Jul 2023
Dell Technologies, Hyderabad, India
Tech Stack: Node.js, Angular, Shell Scripting, PCF
• Reduced manual operational effort by 40% through frontend and backend optimizations.

TECHNICAL SKILLS
Programming                Python, Java, C++, JavaScript/TypeScript, SQL
AI / ML                    Pandas, NumPy, PyTorch, Scikit-Learn, TensorFlow, Hugging Face
Data / Backend             Spring Boot, FastAPI, Flask, Node.js, REST APIs, Kafka, Redis
Frontend                   React.js, Next.js, Angular, TypeScript
Cloud / DevOps             Docker, Kubernetes, Git, GitLab CI/CD, OpenTelemetry, Splunk, Linux, HashiCorp Vault
Databases                  PostgreSQL, SQLite

TECHNICAL PROJECTS
ProBuddy: AI-Powered Applicant Assistance Platform Live Demo
Python, FastAPI, LangChain, ChromaDB, Angular
• Architected a multi-agent AI system comprising Resume Analyzer, Interview Coach, and Career Coach agents.
SciLab: Interactive Physics & Chemistry Simulator Live Demo
TypeScript, Canvas 2D, Vite
• Developed a custom 2D rigid-body physics engine.
Detecto: Code Plagiarism Detection Engine Live Demo
Python, Flask, React, NLTK
• Developed a full-stack code similarity engine.

AWARDS & LEADERSHIP
Awards
Dell Hack2Hire — First Prize
Dell Tech Quiz — First Prize
TCS CodeVita Season 10 — Global Rank 2020 among 100K+ participants
Leadership
Google Developer Student Club and Programming Society, IIIT Bhubaneswar — Organized technical workshops.
"""

class StructuredResumeFactsTests(unittest.TestCase):
    def facts(self):
        return extract_structured_resume_facts(SAMPLE, "master_resume.pdf")

    def test_extracts_both_degrees_and_dates(self):
        education = [f for f in self.facts() if f["category"] == "education"]
        self.assertEqual(len(education), 2)
        self.assertTrue(any("National University" in f["field"] and "Aug 2026" in f["value"] for f in education))
        self.assertTrue(any("International Institute" in f["field"] and "Dec 2020" in f["value"] for f in education))

    def test_extracts_all_four_dell_roles_as_separate_records(self):
        employment = [f for f in self.facts() if f["category"] == "employment"]
        self.assertEqual(len(employment), 4)
        expected = {"Software Engineer 2", "Software Engineer 1",
                    "Software Development Engineer Intern", "Undergraduate Intern"}
        self.assertEqual({f["field"] for f in employment}, expected)
        self.assertTrue(all("Dell Technologies" in f["value"] for f in employment))
        self.assertTrue(all(len(f["evidence"]) < 1800 for f in employment))

    def test_each_fact_has_exact_source_evidence(self):
        for fact in self.facts():
            self.assertIn(fact["evidence"], SAMPLE)
            self.assertEqual(fact["source"], "master_resume.pdf")

    def test_extracts_publication_metric_projects_skills_awards_and_leadership(self):
        facts = self.facts()
        categories = {f["category"] for f in facts}
        self.assertTrue({"publication", "publication_metric", "project", "skills", "award", "leadership"}.issubset(categories))
        projects = {f["field"] for f in facts if f["category"] == "project"}
        self.assertEqual(projects, {"ProBuddy", "SciLab", "Detecto"})
        awards = [f for f in facts if f["category"] == "award"]
        self.assertEqual(len(awards), 3)

    def test_project_records_are_not_merged_together(self):
        projects = [f for f in self.facts() if f["category"] == "project"]
        for fact in projects:
            self.assertNotIn("SciLab:", fact["evidence"] if fact["field"] == "ProBuddy" else "")
            self.assertLess(len(fact["evidence"]), 600)

    def test_deterministic_profile_survives_qwen_failure(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from resume_intelligence import build_profile
        from local_llm import OllamaError
        class BrokenLLM:
            model = "broken-test-model"
            def chat_json(self, system, prompt, schema):
                raise OllamaError("simulated model failure")
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "master_resume.pdf"
            pdf.write_bytes(b"%PDF-test")
            target = Path(tmp) / "candidate_profile.json"
            with patch("resume_intelligence.extract_resume_text", return_value=SAMPLE):
                profile = build_profile(pdf, target, llm=BrokenLLM())
            self.assertGreaterEqual(len(profile["facts"]), 20)
            self.assertEqual(profile["llm_chunks_failed"], 1)
            self.assertEqual(sum(f["category"] == "employment" for f in profile["facts"]), 4)
            self.assertTrue(target.is_file())

    def test_publication_is_one_separate_fact_with_exact_title(self):
        facts = self.facts()
        publications = [f for f in facts if f['category'] == 'publication']
        self.assertEqual(len(publications), 1)
        self.assertIn('Weed Identification using Deep Learning', publications[0]['value'])
        self.assertIn(publications[0]['evidence'], SAMPLE)

    def test_three_projects_have_separate_bounded_evidence(self):
        projects = [f for f in self.facts() if f['category'] == 'project']
        self.assertEqual({f['field'] for f in projects}, {'ProBuddy', 'SciLab', 'Detecto'})
        self.assertTrue(all(len(f['evidence']) < 1200 for f in projects))
        probuddy = next(f for f in projects if f['field'] == 'ProBuddy')
        self.assertNotIn('SciLab:', probuddy['evidence'])
        self.assertNotIn('Detecto:', probuddy['evidence'])

    def test_three_awards_are_extracted_individually(self):
        awards = [f for f in self.facts() if f['category'] == 'award']
        self.assertEqual(len(awards), 3)
        self.assertEqual({f['field'] for f in awards}, {'Dell Hack2Hire', 'Dell Tech Quiz', 'TCS CodeVita Season 10'})

    def test_publication_and_awards_match_despite_inserted_pdf_whitespace(self):
        noisy = SAMPLE.replace('Weed Identification using Deep Learning and Meta-Heuristic Algorithms',
                              'Weed Ident ification using Deep Learning and Meta-Heuristic Algorithms')
        noisy = noisy.replace('TCS CodeVita Season 10 — Global Rank 2020 among 100K+ participants',
                              'TCS CodeVitaSeason 10 —Global Rank 2020among 100K+ participants')
        facts = extract_structured_resume_facts(noisy, 'master_resume.pdf')
        self.assertEqual(sum(f['category'] == 'publication' for f in facts), 1)
        awards = [f for f in facts if f['category'] == 'award']
        self.assertEqual(len(awards), 3)

    def test_dell_roles_remain_four_and_distinct(self):
        employment = [f for f in self.facts() if f['category'] == 'employment']
        self.assertEqual(len(employment), 4)
        self.assertEqual({f['field'] for f in employment}, {
            'Software Engineer 2', 'Software Engineer 1',
            'Software Development Engineer Intern', 'Undergraduate Intern'})

    def test_skills_are_extracted_only_from_technical_skills_section(self):
        facts = self.facts()
        skills = [f for f in facts if f['category'] == 'skills']
        self.assertEqual({f['field'] for f in skills}, {
            'Programming', 'AI / ML', 'Data / Backend', 'Frontend',
            'Cloud / DevOps', 'Databases'})
        self.assertFalse(any('Society' in f['value'] or 'backend optimizations' in f['value'] for f in skills))

    def test_skill_parser_ignores_unrelated_occurrences_outside_section(self):
        inserted = 'Programming Society, IIIT Bhubaneswar — Organized technical workshops.' + chr(10) + 'Programming                Python'
        noisy = SAMPLE.replace('Programming                Python', inserted)
        facts = extract_structured_resume_facts(noisy, 'master_resume.pdf')
        skills = [f for f in facts if f['category'] == 'skills']
        self.assertTrue(any(f['field'] == 'Programming' and 'Python' in f['value'] for f in skills))
        self.assertFalse(any('Society' in f['value'] for f in skills))

    def test_skills_extract_when_pdf_columns_collapse_to_single_spaces(self):
        collapsed = SAMPLE.replace('                ', ' ')
        facts = extract_structured_resume_facts(collapsed, 'master_resume.pdf')
        skills = [f for f in facts if f['category'] == 'skills']
        self.assertEqual({f['field'] for f in skills}, {
            'Programming', 'AI / ML', 'Data / Backend', 'Frontend',
            'Cloud / DevOps', 'Databases'})
        self.assertTrue(any(f['field'] == 'Programming' and 'Python' in f['value'] for f in skills))

if __name__ == "__main__":
    unittest.main()
