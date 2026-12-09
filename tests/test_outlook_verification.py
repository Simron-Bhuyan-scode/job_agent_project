import unittest
from outlook_verification import _host, _trusted, _candidate_links

class OutlookVerificationTests(unittest.TestCase):
    def test_only_https_hosts(self):
        self.assertEqual(_host("https://careers.a-star.edu.sg/verify?id=1"), "careers.a-star.edu.sg")
        self.assertIsNone(_host("http://a-star.edu.sg/verify"))
        self.assertIsNone(_host("javascript:alert(1)"))

    def test_domain_suffix_boundary(self):
        self.assertTrue(_trusted("careers.a-star.edu.sg", ["a-star.edu.sg"]))
        self.assertFalse(_trusted("a-star.edu.sg.attacker.example", ["a-star.edu.sg"]))

    def test_verification_links_are_detected(self):
        html = '<a href="https://careers.a-star.edu.sg/account/verify?token=abc">Verify account</a>'
        hits = _candidate_links(html)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0][1], "careers.a-star.edu.sg")

if __name__ == "__main__":
    unittest.main()
