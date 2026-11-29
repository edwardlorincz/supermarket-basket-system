"""Tests for the InputValidator class.

Run from the Project folder with:  python -m unittest

A check returns None for a valid value and a reason (text) for a bad one.
"""

import unittest
from datetime import datetime

from basket_system.input_validator import InputValidator


DATE_FORMAT = "%d-%m-%Y"
TODAY = datetime.strptime("28-11-2026", DATE_FORMAT)


class TestMemberNumber(unittest.TestCase):

    def setUp(self):
        self.validator = InputValidator()

    def check(self, value):
        """Return what the validator says about value."""
        return self.validator.check_member_number(value)

    def test_numbers_from_the_dataset_are_valid(self):
        for value in ["1808", "2552", "5000"]:
            self.assertTrue(self.check(value) is None, value)

    def test_number_given_as_a_number_is_valid(self):
        self.assertTrue(self.check(1808) is None)

    def test_spaces_around_the_number_are_allowed(self):
        self.assertTrue(self.check(" 1808 ") is None)

    def test_bad_values_are_refused(self):
        bad_values = ["", "   ", "abc", "18o8", "1808.0", "18.5", "-1808",
                      "+1808", "1,808", "1 808", "1808a", "1_808",
                      "١٨٠٨"]
        for value in bad_values:
            self.assertFalse(self.check(value) is None, value)

    # Boundary values: 999 | 1000 ... 9999 | 10000

    def test_999_is_refused(self):
        self.assertFalse(self.check("999") is None)

    def test_1000_is_valid(self):
        self.assertTrue(self.check("1000") is None)

    def test_9999_is_valid(self):
        self.assertTrue(self.check("9999") is None)

    def test_10000_is_refused(self):
        self.assertFalse(self.check("10000") is None)

    def test_zero_is_refused(self):
        self.assertFalse(self.check("0") is None)

    def test_reason_shows_the_bad_value(self):
        reason = self.check("982")
        self.assertTrue("982" in reason)


class TestDate(unittest.TestCase):

    def setUp(self):
        self.validator = InputValidator()

    def check(self, text):
        """Check text as a day-month-year date, with a fixed today."""
        return self.validator.check_date(text, DATE_FORMAT, TODAY)

    def test_dates_from_the_dataset_are_valid(self):
        for text in ["21-07-2015", "01-01-2014", "30-12-2015"]:
            self.assertTrue(self.check(text) is None, text)

    def test_leap_day_in_a_leap_year_is_valid(self):
        self.assertTrue(self.check("29-02-2016") is None)

    def test_spaces_around_the_date_are_allowed(self):
        self.assertTrue(self.check(" 21-07-2015 ") is None)

    def test_bad_values_are_refused(self):
        bad_values = [
            "",             # empty
            "   ",          # only spaces
            "yesterday",    # not a date
            "2015-07-21",   # year first
            "21/07/2015",   # wrong separator
            "21-07-15",     # two-digit year
            "07-21-2015",   # month and day swapped (no month 21)
            "31-02-2015",   # February has no 31st
            "29-02-2015",   # 2015 is not a leap year
            "31-04-2015",   # April has 30 days
            "00-07-2015",   # no day 0
            "21-13-2015",   # no month 13
            "21-07-2015 10:30",  # extra text
        ]
        for text in bad_values:
            self.assertFalse(self.check(text) is None, text)

    # Boundary values: today | tomorrow

    def test_today_is_valid(self):
        self.assertTrue(self.check("28-11-2026") is None)

    def test_tomorrow_is_refused(self):
        self.assertFalse(self.check("29-11-2026") is None)

    def test_real_today_is_used_when_none_is_given(self):
        text = datetime.now().strftime(DATE_FORMAT)
        self.assertTrue(self.validator.check_date(text, DATE_FORMAT) is None)
        reason = self.validator.check_date("01-01-9999", DATE_FORMAT)
        self.assertFalse(reason is None)

    def test_another_date_format_can_be_used(self):
        reason = self.validator.check_date("2015-07-21", "%Y-%m-%d", TODAY)
        self.assertTrue(reason is None)

    def test_reason_shows_an_example_date(self):
        reason = self.check("2015-07-21")
        self.assertTrue("21-07-2015" in reason)


class TestItemName(unittest.TestCase):

    def setUp(self):
        self.validator = InputValidator()

    def check(self, name):
        """Return what the validator says about name."""
        return self.validator.check_item_name(name)

    def test_names_from_the_dataset_are_valid(self):
        names = ["whole milk", "rolls/buns", "liquor (appetizer)",
                 "artif. sweetener", "uht-milk", "flower soil/fertilizer",
                 "UHT"]
        for name in names:
            self.assertTrue(self.check(name) is None, name)

    def test_bad_values_are_refused(self):
        bad_values = ["", "   ", "123", "---", "/", "42 (7)"]
        for name in bad_values:
            self.assertFalse(self.check(name) is None, name)

    def test_one_letter_is_enough(self):
        self.assertTrue(self.check("a") is None)

    # Boundary values: 50 characters | 51 characters

    def test_50_characters_is_valid(self):
        self.assertTrue(self.check("a" * 50) is None)

    def test_51_characters_is_refused(self):
        self.assertFalse(self.check("a" * 51) is None)
