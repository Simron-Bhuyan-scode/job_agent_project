import tempfile
import unittest
from pathlib import Path
from latex_resume import escape, make

class LatexResumeTests(unittest.TestCase):
    def test_escape(self):
        self.assertEqual(escape("A&B_50%"), r"A\&B\_50\%")

    def test_tex_generation(self):
        job = {"title": "Research Engineer"}
        with tempfile.TemporaryDirectory() as folder:
            try:
                pdf, tex = make(1, job, output_dir=folder)
            except RuntimeError as exc:
                if "pdflatex is not installed" in str(exc):
                    self.skipTest("pdflatex not installed")
                raise
            self.assertTrue(Path(pdf).is_file())
            self.assertTrue(Path(tex).is_file())
            self.assertTrue(Path(pdf).read_bytes().startswith(b"%PDF"))

if __name__ == "__main__":
    unittest.main()
