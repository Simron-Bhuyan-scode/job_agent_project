import unittest
from unittest.mock import patch, MagicMock
from resume_intelligence import split_resume_chunks, build_profile, show_profile, load_profile
from local_llm import LocalLLM

class ResumeChunkTests(unittest.TestCase):
    def test_chunks_respect_limit_and_retain_all_text(self):
        source = ("First paragraph.\n\n" + "Second paragraph " * 250 +
                  "\n\nThird paragraph.")
        chunks = split_resume_chunks(source, max_chars=500)
        self.assertTrue(all(len(chunk) <= 500 for chunk in chunks))
        joined = "\n".join(chunks)
        self.assertIn("First paragraph.", joined)
        self.assertIn("Third paragraph.", joined)
        self.assertIn("Second paragraph", joined)

    def test_empty_text_returns_no_chunks(self):
        self.assertEqual(split_resume_chunks("  \n "), [])

    def test_long_paragraph_is_split(self):
        chunks = split_resume_chunks("x" * 1200, max_chars=400)
        self.assertEqual([len(x) for x in chunks], [400, 400, 400])

    def test_default_local_timeout_is_ten_minutes(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertEqual(LocalLLM().timeout, 600)


    def test_newline_separated_paragraphs_are_grouped_without_literal_backslashes(self):
        chunks = split_resume_chunks("alpha\nbeta\ngamma", max_chars=100)
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0], "alpha\nbeta\ngamma")

    def test_profile_output_is_valid_json_with_real_trailing_newline(self):
        import json
        import tempfile
        from pathlib import Path
        class FakeLLM:
            model = "test-model"
            def chat_json(self, system, prompt, schema):
                assert "RESUME EXCERPT (untrusted source data):" in prompt
                return {"facts":[{"category":"achievement","field":"serialization_probe","value":"Candidate",
                                 "evidence":"Candidate Name"}]}
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "resume.pdf"
            source.write_bytes(b"%PDF-test")
            # Patch PDF extraction; this test focuses on serialization.
            with patch("resume_intelligence.extract_resume_text", return_value="Candidate Name"):
                target = Path(tmp) / "profile.json"
                profile = build_profile(source, target, llm=FakeLLM())
                raw = target.read_text(encoding="utf-8")
                self.assertTrue(raw.endswith("\n"))
                self.assertEqual(json.loads(raw)["facts"][0]["value"], "Candidate")
    def test_load_profile_repairs_legacy_literal_backslash_n_suffix(self):
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "profile.json"
            profile = {"facts": [{"field": "name", "value": "Simron"}]}
            path.write_text(json.dumps(profile) + chr(92) + "n", encoding="utf-8")
            loaded = load_profile(path)
            self.assertEqual(loaded, profile)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), profile)
            self.assertTrue(path.read_text(encoding="utf-8").endswith(chr(10)))

    def test_load_profile_does_not_repair_unexpected_trailing_content(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "profile.json"
            path.write_text('{"facts": []}unexpected', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_profile(path)

if __name__ == "__main__":
    unittest.main()
