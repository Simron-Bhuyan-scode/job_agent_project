import csv
import tempfile
import unittest
from pathlib import Path
from job_discovery import load_board_config, parse_workday_board, collect
from unittest.mock import patch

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
                'company,market,provider,board,enabled\n'
                'Micron,Singapore,workday,https://micron.wd1.myworkdayjobs.com/External,true\n',
                encoding='utf-8',
            )
            rows = load_board_config(path)
        self.assertEqual(rows[0]['provider'], 'workday')
        self.assertEqual(rows[0]['company'], 'Micron')

    @patch('job_discovery.workday_robots_allows')
    @patch('job_discovery.fetch_json')
    @patch('job_discovery.fetch_json_post')
    def test_workday_queries_market_and_extracts_job_description(self, mock_post, mock_get, mock_robots):
        mock_post.return_value = {'jobPostings': [{
            'title': 'Intern - Agentic AI Engineer',
            'externalPath': '/job/Intern-Agentic-AI/12345',
            'locationsText': 'Singapore',
        }]}
        mock_get.return_value = {'jobPostingInfo': {
            'jobDescription': '<p>Python, PyTorch and machine learning.</p>',
            'jobReqId': 'REQ-12345',
        }}
        url = 'https://micron.wd1.myworkdayjobs.com/External'
        rows = collect('workday', url, limit=50, search_text='Singapore')
        self.assertEqual(rows[0]['description'], 'Python, PyTorch and machine learning.')
        self.assertEqual(rows[0]['description_status'], 'detail_ok')
        self.assertEqual(rows[0]['requisition'], 'REQ-12345')
        self.assertEqual(mock_post.call_args.args[1]['searchText'], 'Singapore')
        mock_robots.assert_called_once()

    @patch('job_discovery.workday_robots_allows')
    @patch('job_discovery.fetch_json')
    @patch('job_discovery.fetch_json_post')
    def test_workday_reports_missing_description_reason(self, mock_post, mock_get, mock_robots):
        mock_post.return_value = {'jobPostings': [{
            'title': 'Software Engineer',
            'externalPath': '/job/Software-Engineer/123',
            'locationsText': 'Singapore',
        }]}
        from job_discovery import fetch_json as unused
        mock_get.side_effect = RuntimeError('Workday career site returned HTTP 403')
        rows = collect('workday', 'https://micron.wd1.myworkdayjobs.com/External', search_text='Singapore')
        self.assertEqual(rows[0]['description'], '')
        self.assertIn('detail_error: ', rows[0]['description_status'])

    @patch('job_discovery.urlopen')
    def test_robots_fetch_failure_fails_closed(self, mock_urlopen):
        from job_discovery import workday_robots_allows
        mock_urlopen.side_effect = OSError('network unavailable')
        with self.assertRaises(RuntimeError):
            workday_robots_allows('micron.wd1.myworkdayjobs.com', '/wday/cxs/micron/External/jobs')

if __name__ == "__main__":
    unittest.main()
