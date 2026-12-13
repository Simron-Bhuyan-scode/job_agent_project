import csv
import tempfile
import unittest
from pathlib import Path
from job_discovery import load_board_config, parse_workday_board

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

    def test_parses_micron_and_nvidia_workday_sites(self):
        micron = parse_workday_board('https://micron.wd1.myworkdayjobs.com/External')
        self.assertEqual(micron['tenant'], 'micron')
        self.assertEqual(micron['site'], 'External')
        self.assertEqual(micron['host'], 'micron.wd1.myworkdayjobs.com')
        nvidia = parse_workday_board('https://nvidia.wd5.myworkdayjobs.com/en-US/NVIDIAExternalCareerSite')
        self.assertEqual(nvidia['tenant'], 'nvidia')
        self.assertEqual(nvidia['site'], 'NVIDIAExternalCareerSite')
        self.assertEqual(nvidia['locale'], 'en-US')

    def test_rejects_non_workday_hosts_and_ambiguous_paths(self):
        with self.assertRaises(ValueError):
            parse_workday_board('https://example.com/External')
        with self.assertRaises(ValueError):
            parse_workday_board('https://micron.wd1.myworkdayjobs.com/en-US/External/extra')

    def test_workday_config_entry_loads(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'boards.csv'
            path.write_text(
                'company,market,provider,board,enabled\\n'
                'Micron,Singapore,workday,https://micron.wd1.myworkdayjobs.com/External,true\\n',
                encoding='utf-8',
            )
            rows = load_board_config(path)
        self.assertEqual(rows[0]['provider'], 'workday')
        self.assertEqual(rows[0]['company'], 'Micron')

if __name__ == "__main__":
    unittest.main()
