import unittest
from unittest.mock import MagicMock
from astar_application import (
    _matches_label, QUALIFICATIONS, DELL_EXPERIENCE,
    RESEARCH_AREA, prepare_application, _application_form_ready
)

class AStarApplicationTests(unittest.TestCase):
    def test_country_label_does_not_match_country_of_study(self):
        meta = {"labels": ["Country of Study"], "aria": "", "placeholder": "",
                "name": "countryOfStudy", "id": "countryOfStudy"}
        self.assertFalse(_matches_label(meta, ("Country",)))
        self.assertTrue(_matches_label(meta, ("Country of Study",)))

    def test_personal_country_and_citizenship_are_distinct(self):
        self.assertEqual(QUALIFICATIONS[0]["country"], "Singapore")
        self.assertEqual(QUALIFICATIONS[1]["country"], "India")

    def test_qualification_dates_match_resume_months(self):
        self.assertEqual((QUALIFICATIONS[0]["start"], QUALIFICATIONS[0]["end"]),
                         ("Aug 2026", "Dec 2027"))
        self.assertEqual((QUALIFICATIONS[1]["start"], QUALIFICATIONS[1]["end"]),
                         ("Dec 2020", "Jun 2024"))

    def test_four_dell_roles_are_retained_in_chronological_order(self):
        self.assertEqual([x["title"] for x in DELL_EXPERIENCE], [
            "Undergraduate Intern", "Software Development Engineer Intern",
            "Software Engineer 1", "Software Engineer 2"
        ])
        self.assertEqual(len(DELL_EXPERIENCE), 4)

    def test_research_area_is_coursework_not_completed_chip_claim(self):
        self.assertIn("coursework", RESEARCH_AREA.lower())
        self.assertIn("not claims of completed chip designs", RESEARCH_AREA)

    def test_closed_application_page_stops_without_action(self):
        page = MagicMock()
        page.is_closed.return_value = True
        self.assertFalse(prepare_application(page, None))


    def test_portalcareer_landing_is_not_treated_as_application_form(self):
        page = MagicMock()
        page.is_closed.return_value = False
        page.url = "https://career44.sapsf.com/portalcareer?company=ASTARPRD"
        self.assertFalse(_application_form_ready(page))

if __name__ == "__main__":
    unittest.main()
