import unittest
from unittest.mock import patch
from registration import generate_password, _score_field, _unique_best, _field_metadata, _visible_frames, prepare_registration, _residence_field_score, DEFAULT_RESIDENCE_COUNTRY

class RegistrationTests(unittest.TestCase):
    def test_password_meets_screenshot_constraints(self):
        for _ in range(100):
            value = generate_password()
            self.assertGreaterEqual(len(value), 8)
            self.assertLessEqual(len(value), 18)
            self.assertTrue(value.isascii())
            self.assertFalse(any(ch.isspace() for ch in value))
            self.assertTrue(any(ch.isupper() for ch in value))
            self.assertTrue(any(ch.islower() for ch in value))
            self.assertTrue(any(not ch.isalpha() for ch in value))

    def test_invalid_length_rejected(self):
        for length in (7, 19):
            with self.assertRaises(ValueError):
                generate_password(length)


    @patch("builtins.input", return_value="NO")
    def test_register_not_clicked_without_consent(self, _):
        from unittest.mock import MagicMock
        from registration import click_register_after_consent
        page = MagicMock()
        self.assertFalse(click_register_after_consent(page))
        page.get_by_role.assert_not_called()


    def test_field_match_uses_semantic_metadata(self):
        items = [
            {"meta": {"name":"email", "id":"email", "placeholder":"Email address", "labels":"", "aria":"", "autocomplete":"email"}},
            {"meta": {"name":"emailConfirm", "id":"emailConfirm", "placeholder":"Retype Email Address", "labels":"", "aria":"", "autocomplete":""}},
            {"meta": {"name":"firstName", "id":"firstName", "placeholder":"First Name", "labels":"", "aria":"", "autocomplete":"given-name"}},
            {"meta": {"name":"lastName", "id":"lastName", "placeholder":"Last Name", "labels":"", "aria":"", "autocomplete":"family-name"}},
        ]
        self.assertIs(_unique_best(items, "email"), items[0])
        self.assertIs(_unique_best(items, "email_confirm"), items[1])
        self.assertIs(_unique_best(items, "first"), items[2])
        self.assertIs(_unique_best(items, "last"), items[3])

    def test_ambiguous_name_fields_are_not_guessed(self):
        a = {"meta": {"name":"name1", "id":"one", "placeholder":"First Name", "labels":"", "aria":"", "autocomplete":""}}
        b = {"meta": {"name":"name2", "id":"two", "placeholder":"First Name", "labels":"", "aria":"", "autocomplete":""}}
        self.assertIsNone(_unique_best([a,b], "first"))


    def test_field_metadata_survives_frame_closing_during_count(self):
        from unittest.mock import MagicMock
        frame = MagicMock()
        frame.is_detached.return_value = False
        frame.locator.side_effect = RuntimeError("TargetClosedError")
        self.assertEqual(_field_metadata(frame), [])

    def test_closed_page_returns_no_frames(self):
        from unittest.mock import MagicMock
        page = MagicMock()
        page.is_closed.return_value = True
        self.assertEqual(_visible_frames(page), [])

    def test_prepare_registration_stops_cleanly_if_page_is_closed(self):
        from unittest.mock import MagicMock
        page = MagicMock()
        page.is_closed.return_value = True
        self.assertFalse(prepare_registration(page))


    def test_singapore_is_default_residence_country(self):
        self.assertEqual(DEFAULT_RESIDENCE_COUNTRY, "Singapore")

    def test_residence_match_requires_residence_context(self):
        self.assertGreaterEqual(_residence_field_score({
            "name":"countryOfResidence", "id":"countryOfResidence",
            "placeholder":"Country/Region of Residence", "labels":"", "aria":""
        }), 8)
        self.assertEqual(_residence_field_score({
            "name":"nationality", "id":"nationality",
            "placeholder":"Country", "labels":"Nationality", "aria":""
        }), 0)

    def test_current_country_does_not_match_citizenship_or_birth_country(self):
        for key in ("citizenship", "passportCountry", "countryOfBirth"):
            self.assertEqual(_residence_field_score({"name":key,"id":key}), 0)


    def test_residence_match_normalises_camel_case_and_separators(self):
        from registration import _residence_field_score
        for name in ("countryOfResidence", "country_of_residence", "country-of-residence"):
            self.assertGreaterEqual(_residence_field_score({"name": name}), 8)
        for name in ("countryOfBirth", "country_of_birth", "passportCountry"):
            self.assertEqual(_residence_field_score({"name": name}), 0)

    def test_bare_country_dropdown_is_not_assumed_to_be_residence(self):
        from registration import _residence_field_score
        self.assertEqual(_residence_field_score({"name": "country", "id": "country"}), 0)

if __name__ == "__main__":
    unittest.main()
