import csv
import tempfile
import unittest
from pathlib import Path
from job_discovery import load_board_config

class BoardConfigTests(unittest.TestCase):
    def test_loads_only_enabled_verified_boards(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "boards.csv"
            path.write_text(
                "company,market,provider,board,enabled\n"
                "Acme,Singapore,greenhouse,acme-board,true\n"
                "Blank,Singapore,lever,,true\n"
                "Disabled,Japan,lever,disabled-board,false\n",
                encoding="utf-8",
            )
            rows = load_board_config(path)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["company"], "Acme")
        self.assertEqual(rows[0]["provider"], "greenhouse")

    def test_rejects_unsupported_provider_and_invalid_board(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "boards.csv"
            path.write_text(
                "company,market,provider,board,enabled\n"
                "Bad,Singapore,indeed,board,true\n",
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_board_config(path)

    def test_requires_config_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "boards.csv"
            path.write_text("company,market\nAcme,Singapore\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_board_config(path)

if __name__ == "__main__":
    unittest.main()
