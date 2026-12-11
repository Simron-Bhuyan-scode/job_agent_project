import unittest
from unittest.mock import patch, MagicMock
from resume_intelligence import split_resume_chunks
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

if __name__ == "__main__":
    unittest.main()
