import csv
import tempfile
import unittest
from urllib.error import HTTPError
from pathlib import Path
from job_discovery import (load_board_config, parse_workday_board, collect,
                           extract_workday_job_page, workday_sitemap_urls, parse_dell_oracle_board, collect_dell_oracle_public_pages)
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
    @patch('job_discovery.fetch_text')
    @patch('job_discovery.workday_sitemap_urls')
    def test_workday_discovers_jobposting_from_permitted_sitemap(self, mock_sitemap, mock_text, mock_robots):
        page_url = 'https://micron.wd1.myworkdayjobs.com/External/job/AI-Intern/123'
        mock_sitemap.return_value = [page_url]
        mock_text.return_value = '''<html><head><script type="application/ld+json">
        {"@context":"https://schema.org","@type":"JobPosting",
         "title":"Intern - Agentic AI Engineer",
         "identifier":{"value":"REQ-12345"},
         "description":"<p>Python, PyTorch and machine learning.</p>",
         "jobLocation":{"address":{"addressLocality":"Singapore","addressCountry":"Singapore"}}}
        </script></head></html>'''
        rows = collect('workday', 'https://micron.wd1.myworkdayjobs.com/External',
                       limit=50, search_text='Singapore')
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['title'], 'Intern - Agentic AI Engineer')
        self.assertEqual(rows[0]['description'], 'Python, PyTorch and machine learning.')
        self.assertEqual(rows[0]['requisition'], 'REQ-12345')
        self.assertIn('Singapore', rows[0]['location'])
        self.assertEqual(rows[0]['description_status'], 'sitemap_jobposting')
        self.assertEqual(mock_sitemap.call_args.args[0],
                         'https://micron.wd1.myworkdayjobs.com/External/siteMap.xml')
        mock_robots.assert_called_once()

    def test_workday_ignores_pages_without_jobposting_schema(self):
        html_text = '<html><head><title>Micron Careers</title></head><body>Careers</body></html>'
        self.assertIsNone(extract_workday_job_page(
            html_text, 'https://micron.wd1.myworkdayjobs.com/External/'
        ))

    @patch('job_discovery.workday_robots_allows')
    @patch('job_discovery.fetch_text')
    def test_sitemap_stays_on_allowed_host_and_site_prefix(self, mock_fetch, mock_robots):
        mock_fetch.return_value = '''<?xml version="1.0"?>
        <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
          <url><loc>https://micron.wd1.myworkdayjobs.com/External/job/one</loc></url>
          <url><loc>https://evil.example/External/job/two</loc></url>
          <url><loc>https://micron.wd1.myworkdayjobs.com/Other/job/three</loc></url>
        </urlset>'''
        urls = workday_sitemap_urls(
            'https://micron.wd1.myworkdayjobs.com/External/siteMap.xml',
            'micron.wd1.myworkdayjobs.com', 'External', limit=10
        )
        self.assertEqual(urls, ['https://micron.wd1.myworkdayjobs.com/External/job/one'])
        mock_robots.assert_called_once()

    @patch('job_discovery.urlopen')
    def test_robots_fetch_failure_fails_closed(self, mock_urlopen):
        from job_discovery import workday_robots_allows, workday_robots_parser
        workday_robots_parser.cache_clear()
        mock_urlopen.side_effect = OSError('network unavailable')
        with self.assertRaisesRegex(RuntimeError, 'micron.wd1.myworkdayjobs.com.*OSError'):
            workday_robots_allows('micron.wd1.myworkdayjobs.com', '/External/siteMap.xml')
        workday_robots_parser.cache_clear()

    @patch('job_discovery.urlopen')
    def test_robots_http_error_reports_status_and_host(self, mock_urlopen):
        from job_discovery import workday_robots_allows, workday_robots_parser
        workday_robots_parser.cache_clear()
        mock_urlopen.side_effect = HTTPError('https://enterpriseplatform.dell.com/robots.txt', 429, 'Too Many Requests', {}, None)
        with self.assertRaisesRegex(RuntimeError, 'enterpriseplatform.dell.com: HTTP 429'):
            workday_robots_allows('enterpriseplatform.dell.com', '/hcmUI/CandidateExperience/en/sites/careers/jobs')
        workday_robots_parser.cache_clear()

    def test_parses_only_official_dell_oracle_search_url(self):
        board = parse_dell_oracle_board('https://enterpriseplatform.dell.com/hcmUI/CandidateExperience/en/sites/careers/jobs?mode=location')
        self.assertEqual(board['host'], 'enterpriseplatform.dell.com')
        self.assertEqual(board['job_prefix'], '/hcmUI/CandidateExperience/en/sites/careers/job/')
        with self.assertRaises(ValueError):
            parse_dell_oracle_board('https://example.com/hcmUI/CandidateExperience/en/sites/careers/jobs')
        with self.assertRaises(ValueError):
            parse_dell_oracle_board('https://enterpriseplatform.dell.com/other/jobs')

    @patch('job_discovery.workday_robots_allows')
    @patch('job_discovery.fetch_text')
    def test_dell_oracle_collects_only_public_jobposting_pages(self, mock_fetch, mock_robots):
        board = 'https://enterpriseplatform.dell.com/hcmUI/CandidateExperience/en/sites/careers/jobs'
        detail = 'https://enterpriseplatform.dell.com/hcmUI/CandidateExperience/en/sites/careers/job/292343'
        mock_fetch.side_effect = [
            '<a href="/hcmUI/CandidateExperience/en/sites/careers/job/292343">Software Engineer 2</a>'
            '<a href="https://evil.example/hcmUI/CandidateExperience/en/sites/careers/job/999">bad</a>',
            '''<script type="application/ld+json">
            {"@context":"https://schema.org","@type":"JobPosting",
             "title":"Software Engineer 2","identifier":{"value":"292343"},
             "description":"Python, Java and REST APIs",
             "jobLocation":{"address":{"addressLocality":"Singapore","addressCountry":"Singapore"}}}
            </script>'''
        ]
        rows = collect_dell_oracle_public_pages(board, limit=10, search_text='Singapore')
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['title'], 'Software Engineer 2')
        self.assertEqual(rows[0]['requisition'], '292343')
        self.assertEqual(rows[0]['description'], 'Python, Java and REST APIs')
        self.assertEqual(mock_fetch.call_count, 2)
        self.assertEqual(mock_robots.call_count, 2)

    @patch('job_discovery.workday_robots_allows')
    @patch('job_discovery.fetch_text')
    def test_dell_oracle_does_not_call_private_api_when_search_html_has_no_links(self, mock_fetch, mock_robots):
        mock_fetch.return_value = '<html><body>Search page shell</body></html>'
        with self.assertRaisesRegex(RuntimeError, 'No undocumented Oracle API'):
            collect_dell_oracle_public_pages('https://enterpriseplatform.dell.com/hcmUI/CandidateExperience/en/sites/careers/jobs')
        mock_robots.assert_called_once()

    def test_dell_oracle_board_can_be_loaded_from_registry(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'boards.csv'
            path.write_text(
                'company,market,provider,board,enabled\n'
                'Dell Technologies,Singapore,oracle_ce,https://enterpriseplatform.dell.com/hcmUI/CandidateExperience/en/sites/careers/jobs,true\n',
                encoding='utf-8',
            )
            rows = load_board_config(path)
        self.assertEqual(rows[0]['provider'], 'oracle_ce')
        self.assertEqual(rows[0]['company'], 'Dell Technologies')

if __name__ == "__main__":
    unittest.main()
